"""The docling engine (ADR-0029): the only module that imports docling. It runs inside the leg's child process.

PDFs and images go through docling's standard pipeline: the layout model, TableFormer for tables, and Tesseract
(``spa`` then ``eng``) for regions without a text layer, which in e-SEIA is about half the PDFs. Tesseract runs
behind ``tesseract-osd-guard``, which keeps docling from turning sparse pages upside down. HTML and Office
files use docling's own backends and come out as one page. The models are read from ``artifacts_path`` (baked into
the image); nothing is downloaded at parse time.
"""

import hashlib
import importlib.metadata
import os
import shutil
import subprocess
import tempfile
from pathlib import Path
from typing import Any

import pypdfium2
import pypdfium2.raw as pdfium_raw
from docling.datamodel.accelerator_options import AcceleratorDevice, AcceleratorOptions
from docling.datamodel.base_models import ConversionStatus, InputFormat
from docling.datamodel.pipeline_options import PdfPipelineOptions, TesseractCliOcrOptions
from docling.document_converter import (
    DocumentConverter,
    ExcelFormatOption,
    HTMLFormatOption,
    ImageFormatOption,
    PdfFormatOption,
    PowerpointFormatOption,
    WordFormatOption,
)

from hif_docparse.engine import (
    EncryptedError,
    EngineOutput,
    Page,
    PageRangeError,
    ParseOptions,
    UnparseableError,
)
from hif_docparse.samples import text_pdf
from hif_docparse.settings import Settings

_PACKAGES = ("docling", "docling-core", "docling-parse", "docling-ibm-models", "torch")
_GUARD = Path(__file__).with_name("tesseract-osd-guard")
_TIMEOUT_MARGIN_S = 30.0  # docling's own timeout fires first and returns the pages it has (status partial)
# Bump when docparse's own code changes what a parse returns, so the fingerprint (part of a parse's identity)
# tells old results from new. 2: a paragraph across a page break is split by page.
_OUTPUT_REVISION = "2"


class DoclingEngine:
    def __init__(self, settings: Settings) -> None:
        self._settings = settings
        os.environ["DOCPARSE_OSD_MIN_CONFIDENCE"] = str(settings.osd_min_confidence)  # read by the guard
        options = PdfPipelineOptions(
            do_ocr=True,
            ocr_options=TesseractCliOcrOptions(lang=list(settings.ocr_langs), tesseract_cmd=str(_GUARD)),
            do_table_structure=settings.table_structure,
            generate_page_images=False,
            generate_picture_images=False,
            generate_parsed_pages=True,  # keeps each text cell's from_ocr and confidence, for the per-page OCR flag
            document_timeout=max(settings.timeout_s - _TIMEOUT_MARGIN_S, _TIMEOUT_MARGIN_S),
            accelerator_options=AcceleratorOptions(num_threads=settings.num_threads, device=AcceleratorDevice.CPU),
        )
        if settings.artifacts_path:
            options.artifacts_path = settings.artifacts_path
        self._converter = DocumentConverter(
            allowed_formats=[
                InputFormat.PDF,
                InputFormat.IMAGE,
                InputFormat.DOCX,
                InputFormat.XLSX,
                InputFormat.PPTX,
                InputFormat.HTML,
            ],
            format_options={
                InputFormat.PDF: PdfFormatOption(pipeline_options=options),
                InputFormat.IMAGE: ImageFormatOption(pipeline_options=options),
                InputFormat.DOCX: WordFormatOption(),
                InputFormat.XLSX: ExcelFormatOption(),
                InputFormat.PPTX: PowerpointFormatOption(),
                InputFormat.HTML: HTMLFormatOption(),
            },
        )

    def fingerprint(self) -> dict[str, str]:
        """What the output depends on besides the bytes and the config: part of a parse's identity."""
        versions = {name: importlib.metadata.version(name) for name in _PACKAGES}
        return versions | {
            "docparse_output": _OUTPUT_REVISION,
            "tesseract": _tesseract_version(),
            "ocr_langs": ",".join(self._settings.ocr_langs),
            "models_sha256": _models_sha256(self._settings.artifacts_path),
        }

    def warm(self) -> None:
        """Parse a real one-page PDF, so the models load now and a broken model file fails the start, not a user."""
        with tempfile.TemporaryDirectory(prefix="docparse-warm-") as tmp:
            path = Path(tmp) / "warm.pdf"
            path.write_bytes(text_pdf([["Resolución de calificación ambiental"]]))
            self.parse(path, ParseOptions(max_pages=1))

    def parse(self, path: Path, options: ParseOptions) -> EngineOutput:
        page_count = _pdf_page_count(path) if path.suffix == ".pdf" else 0
        if page_count and options.first_page > page_count:
            raise PageRangeError(f"first_page {options.first_page} is past the last page ({page_count})")
        result = self._converter.convert(
            path,
            raises_on_error=False,
            max_file_size=self._settings.max_bytes,
            page_range=(options.first_page, options.last_page),
        )
        if result.status not in {ConversionStatus.SUCCESS, ConversionStatus.PARTIAL_SUCCESS}:
            raise UnparseableError(f"docling could not convert the document ({result.status.value})")
        document = result.document
        _split_across_pages(document)
        numbers = sorted(document.pages)
        if numbers:
            ocr = _ocr_by_page(result.pages)
            pages = [
                Page(
                    page_no=n,
                    text=document.export_to_text(page_no=n),
                    markdown=document.export_to_markdown(page_no=n),
                    ocr=n in ocr,
                    ocr_confidence=ocr.get(n),
                )
                for n in numbers
            ]
        else:  # HTML and Office documents have no pages
            pages = [
                Page(
                    page_no=1,
                    text=document.export_to_text(),
                    markdown=document.export_to_markdown(),
                    ocr=False,
                    ocr_confidence=None,
                )
            ]
        total = page_count or len(pages)
        output = EngineOutput(
            status="success" if result.status is ConversionStatus.SUCCESS else "partial",
            paginated=bool(numbers),
            page_count=total,
            truncated=bool(numbers) and max(numbers) < total,
            pages=pages,
            errors=sorted({str(error.component_type.value) for error in result.errors}),
        )
        if options.include_document:
            exported: dict[str, Any] = document.export_to_dict()
            output["document"] = exported
        return output


def build(settings: Settings) -> DoclingEngine:
    return DoclingEngine(settings)


def _pdf_page_count(path: Path) -> int:
    """The file's page count, before docling runs. An encrypted or broken PDF is rejected here, cheaply."""
    try:
        pdf = pypdfium2.PdfDocument(str(path))
    except pypdfium2.PdfiumError as exc:
        if exc.err_code == pdfium_raw.FPDF_ERR_PASSWORD:
            raise EncryptedError("the PDF needs a password") from exc
        raise UnparseableError("the PDF is damaged") from exc
    try:
        return len(pdf)
    finally:
        pdf.close()


def _split_across_pages(document: Any) -> None:
    """Give each page its own words. docling's reading order merges a paragraph that continues on the next page
    into one item, exported under its first page; its provenance keeps one character span per page. Split such
    an item into one item per span, in place and in reading order. Spans that are out of order or outside the
    text are left as docling made them."""
    for item in [text for text in document.texts if len(text.prov) > 1]:
        whole: str = item.text
        provs = list(item.prov)
        spans = [prov.charspan for prov in provs]
        ends = [0, *(end for _, end in spans)]
        if any(start < ends[i] or end < start or end > len(whole) for i, (start, end) in enumerate(spans)):
            continue
        item.text = item.orig = whole[spans[0][0] : spans[0][1]]
        item.prov = [provs[0]]
        previous = item
        for prov, (start, end) in zip(provs[1:], spans[1:], strict=True):
            piece = item.model_copy(deep=True)
            piece.text = piece.orig = whole[start:end]
            piece.prov = [prov]
            piece.children = []
            document.insert_item_after_sibling(new_item=piece, sibling=previous)
            previous = piece


def _ocr_by_page(pages: list[Any]) -> dict[int, float]:
    """Page number (1-based, as docling numbers them) to the mean confidence of its OCR cells, for pages with any."""
    found: dict[int, float] = {}
    for page in pages:
        parsed = page.parsed_page
        if parsed is None:
            continue
        scores = [cell.confidence for cell in parsed.textline_cells if cell.from_ocr]
        if scores:
            found[page.page_no] = round(sum(scores) / len(scores), 4)
    return found


def _tesseract_version() -> str:
    binary = shutil.which("tesseract")
    if binary is None:
        return "missing"
    completed = subprocess.run([binary, "--version"], capture_output=True, text=True, check=False, timeout=30)  # noqa: S603  a fixed argv on the resolved binary
    lines = (completed.stdout or completed.stderr).splitlines()
    return lines[0].strip() if lines else "unknown"


def _models_sha256(artifacts_path: str) -> str:
    """A hash of the model files' names and sizes: cheap, and it changes when a model is swapped."""
    if not artifacts_path:
        return "default-cache"
    root = Path(artifacts_path)
    digest = hashlib.sha256()
    for file in sorted(p for p in root.rglob("*") if p.is_file()):
        digest.update(f"{file.relative_to(root)}\0{file.stat().st_size}\n".encode())
    return digest.hexdigest()
