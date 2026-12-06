"""The per-page text a parser hands to the chunker (design §5.6b). Pure data: no I/O, no database, no storage."""

from dataclasses import dataclass


@dataclass(frozen=True)
class TextPage:
    page_no: int  # 1-based
    text: str  # what gets indexed
    markdown: str = ""  # the page's Markdown (Docling); only its `#` headings are read
    ocr: bool = False  # some of the page's text came from OCR
    ocr_confidence: float | None = None  # mean OCR confidence, 0..1; None when no OCR ran on the page


@dataclass(frozen=True)
class SkippedPage:
    """A page with no usable text. It produces no chunk text but still advances the page numbering."""

    page_no: int
