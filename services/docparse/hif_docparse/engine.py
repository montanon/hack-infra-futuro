"""What the service needs from a parsing engine. Only ``docling_engine`` imports docling; tests use a scripted one."""

import importlib
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Literal, NotRequired, Protocol, TypedDict, cast

from hif_docparse.settings import Settings

# Bump when docparse's own code changes what it returns for the same input (a parse's text, or the members an
# unpack lists and how it names them), so a client keying results on it re-parses or re-unpacks.
# 2: a paragraph across a page break is split by page. 3: signed acts, KML and KMZ. 4: /unpack.
OUTPUT_REVISION = "4"


class EngineError(Exception):
    """A failure that belongs to the document. Its message is ours and never quotes the document."""

    kind = "internal"


class UnparseableError(EngineError):
    """Corrupt, or rejected by the engine: retrying will not help."""

    kind = "unparseable"


class EncryptedError(UnparseableError):
    kind = "encrypted"


class PageRangeError(EngineError):
    """``first_page`` is past the end of the document."""

    kind = "page_out_of_range"


@dataclass(frozen=True)
class ParseOptions:
    """Which pages to parse, and what to return. A window (``first_page``) lets a client split a huge PDF."""

    first_page: int = 1
    max_pages: int = 500
    include_document: bool = False

    @property
    def last_page(self) -> int:
        return self.first_page + self.max_pages - 1


class Page(TypedDict):
    page_no: int
    text: str
    markdown: str
    ocr: bool  # some of the page's text came from OCR
    ocr_confidence: float | None  # mean confidence (0-1) of the OCR text on the page; None when there was none


class EngineOutput(TypedDict):
    status: Literal["success", "partial"]
    paginated: bool  # False for HTML and Office text: one page holds everything
    page_count: int  # pages in the file, which can exceed the pages parsed
    truncated: bool  # the file has pages after the last one parsed
    pages: list[Page]
    errors: list[str]  # the engine components that failed on a partial parse, never their messages
    document: NotRequired[dict[str, Any]]  # the lossless DoclingDocument, on request


class Engine(Protocol):
    def fingerprint(self) -> dict[str, str]: ...

    def warm(self) -> None: ...

    def parse(self, path: Path, options: ParseOptions) -> EngineOutput: ...


EngineFactory = Callable[[Settings], Engine]


def load_factory(target: str) -> EngineFactory:
    module_name, _, attribute = target.partition(":")
    return cast("EngineFactory", getattr(importlib.import_module(module_name), attribute))
