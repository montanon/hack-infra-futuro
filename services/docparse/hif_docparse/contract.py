"""The JSON the service returns. ``schema_version`` changes when a field changes meaning or goes away."""

from typing import Any, Literal

from pydantic import BaseModel, Field

SCHEMA_VERSION: Literal[1] = 1


class Source(BaseModel):
    sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    bytes: int
    media_type: str  # detected from the bytes, never from a name


class PageOut(BaseModel):
    page_no: int  # 1-based; HTML and Office text documents have one page
    text: str
    markdown: str  # keeps tables and headings
    ocr: bool  # some of the page's text came from OCR
    ocr_confidence: float | None  # mean confidence (0-1) of the page's OCR text; None when the page had none


class ParseResult(BaseModel):
    """A parse is identified by ``(source.sha256, engine, config_sha256)``: store it and do not re-derive it.

    The same bytes give the same text on the same image; across machines, model files or Tesseract data the text
    can differ, which is why the engine fingerprint is part of the identity.
    """

    schema_version: Literal[1] = SCHEMA_VERSION
    source: Source
    engine: dict[str, str]  # package versions, Tesseract version and languages, model files hash
    config_sha256: str
    status: Literal["success", "partial"]
    paginated: bool
    page_count: int  # pages in the whole file, whatever window was parsed
    truncated: bool  # the file has pages after the last one parsed (``first_page`` + ``max_pages`` - 1)
    pages: list[PageOut]
    errors: list[str]  # engine components that failed on a partial parse
    duration_ms: int
    document: dict[str, Any] | None = None  # the lossless DoclingDocument, when ``include_document=true``


class Problem(BaseModel):
    """The body of every error response."""

    error: str  # a stable code: too_large, unsupported_format, unparseable, busy, starting, timeout, ...
    detail: str
