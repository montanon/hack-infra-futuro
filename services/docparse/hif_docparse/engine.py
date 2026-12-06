"""What the service needs from a parsing engine. Only ``docling_engine`` imports docling; tests use a scripted one."""

import importlib
from collections.abc import Callable
from pathlib import Path
from typing import Any, Literal, NotRequired, Protocol, TypedDict, cast

from hif_docparse.settings import Settings


class EngineError(Exception):
    """A failure that belongs to the document. Its message is ours and never quotes the document."""

    kind = "internal"


class UnparseableError(EngineError):
    """Corrupt, encrypted, or rejected by the engine: retrying will not help."""

    kind = "unparseable"


class Page(TypedDict):
    page_no: int
    text: str
    markdown: str


class EngineOutput(TypedDict):
    status: Literal["success", "partial"]
    paginated: bool  # False for HTML and Office text: one page holds everything
    page_count: int  # pages in the file, which can exceed the pages parsed
    truncated: bool
    pages: list[Page]
    errors: list[str]  # the engine components that failed on a partial parse, never their messages
    document: NotRequired[dict[str, Any]]  # the lossless DoclingDocument, on request


class Engine(Protocol):
    def fingerprint(self) -> dict[str, str]: ...

    def warm(self) -> None: ...

    def parse(self, path: Path, *, max_pages: int, include_document: bool) -> EngineOutput: ...


EngineFactory = Callable[[Settings], Engine]


def load_factory(target: str) -> EngineFactory:
    module_name, _, attribute = target.partition(":")
    return cast("EngineFactory", getattr(importlib.import_module(module_name), attribute))
