"""The docling engine (ADR-0028): the only module that imports docling. It runs inside the leg's child process.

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

from hif_docparse.engine import EngineOutput, Page, UnparseableError
from hif_docparse.samples import text_pdf
from hif_docparse.settings import Settings

_PACKAGES = ("docling", "docling-core", "docling-parse", "docling-ibm-models", "torch")
_GUARD = Path(__file__).with_name("tesseract-osd-guard")
_TIMEOUT_MARGIN_S = 30.0  # docling's own timeout fires first and returns the pages it has (status partial)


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
            "tesseract": _tesseract_version(),
            "ocr_langs": ",".join(self._settings.ocr_langs),
            "models_sha256": _models_sha256(self._settings.artifacts_path),
        }

    def warm(self) -> None:
        """Parse a real one-page PDF, so the models load now and a broken model file fails the start, not a user."""
        with tempfile.TemporaryDirectory(prefix="docparse-warm-") as tmp:
            path = Path(tmp) / "warm.pdf"
            path.write_bytes(text_pdf([["Resolución de calificación ambiental"]]))
            self.parse(path, max_pages=1, include_document=False)

    def parse(self, path: Path, *, max_pages: int, include_document: bool) -> EngineOutput:
        page_count = _pdf_page_count(path) if path.suffix == ".pdf" else 0
        truncated = page_count > max_pages
        result = self._converter.convert(
            path,
            raises_on_error=False,
            max_file_size=self._settings.max_bytes,
            page_range=(1, max_pages),
        )
        if result.status not in {ConversionStatus.SUCCESS, ConversionStatus.PARTIAL_SUCCESS}:
            raise UnparseableError(f"docling could not convert the document ({result.status.value})")
        document = result.document
        numbers = sorted(document.pages)
        if numbers:
            pages = [
                Page(
                    page_no=n,
                    text=document.export_to_text(page_no=n),
                    markdown=document.export_to_markdown(page_no=n),
                )
                for n in numbers
            ]
        else:  # HTML and Office documents have no pages
            pages = [Page(page_no=1, text=document.export_to_text(), markdown=document.export_to_markdown())]
        output = EngineOutput(
            status="success" if result.status is ConversionStatus.SUCCESS else "partial",
            paginated=bool(numbers),
            page_count=page_count or len(pages),
            truncated=truncated,
            pages=pages,
            errors=sorted({str(error.component_type.value) for error in result.errors}),
        )
        if include_document:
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
        raise UnparseableError("the PDF is encrypted or damaged") from exc
    try:
        return len(pdf)
    finally:
        pdf.close()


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
