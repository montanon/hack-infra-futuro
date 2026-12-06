"""The client of docparse, the parsing service (HIF-107; contract in design §5.6b).

docparse takes a file's bytes and returns its text page by page. It owns the parser (Docling); this side owns
storage, chunking and search. The contract, as agreed with docparse's owner:

* ``POST /parse?first_page=F&max_pages=N``: the raw bytes, no file name; 200 gives a ``ParseResult`` (schema
  version 1) for that window of pages (at most 500). ``truncated`` means pages follow the window, and
  ``page_count`` is always the whole file's. ``X-Content-SHA256`` makes docparse check the bytes it received.
* ``POST /unpack``: an archive's raw bytes; 200 gives a stored ZIP of its manifest and members (``unpack.py``),
  written to a file because a ZIP is read from its end.
* ``GET /ready``: 200 once the models are warm. ``GET /version``: the engine and ``config_sha256``.
* Errors are ``{error, detail}`` with a status that says what to do next: ``Outcome.FINAL`` (record and stop),
  ``Outcome.RETRY`` (spend an attempt) or ``Outcome.WAIT`` (busy or starting: try later, attempt not spent).

The base URL comes from ``DOCPARSE_URL``, with no default: a deploy that forgets it fails at start.
"""

import hashlib
import http.client
import json
import shutil
import urllib.error
import urllib.request
from collections.abc import Iterator, Mapping, Sequence
from contextlib import contextmanager
from dataclasses import dataclass
from enum import Enum
from http import HTTPStatus
from pathlib import Path
from typing import Any, BinaryIO, Literal, Protocol

from pydantic_settings import BaseSettings, SettingsConfigDict

from hif_documents.pages import TextPage

SCHEMA_VERSION = 1
DEFAULT_MAX_PAGES = 500  # docparse's largest window
UNREACHABLE = 0  # pseudo-status: no HTTP answer at all (refused, reset, DNS). Released, never spends an attempt.


class Outcome(Enum):
    FINAL = "final"
    RETRY = "retry"
    WAIT = "wait"


# HTTP status -> (what the caller does, the parse_run status when it is final)
_ERRORS: Mapping[int, tuple[Outcome, str]] = {
    400: (Outcome.FINAL, "failed"),  # empty, unparseable, sha256_mismatch, page_out_of_range (encrypted: below)
    408: (Outcome.RETRY, "failed"),
    413: (Outcome.FINAL, "too_large"),
    415: (Outcome.FINAL, "unsupported"),
    UNREACHABLE: (Outcome.WAIT, "failed"),  # docparse down or restarting: nothing is known about the file
    500: (Outcome.RETRY, "failed"),
    502: (Outcome.RETRY, "failed"),
    503: (Outcome.WAIT, "failed"),
    504: (Outcome.RETRY, "failed"),
    507: (Outcome.FINAL, "failed"),
}


class DocparseError(Exception):
    """docparse refused or failed. ``final_status`` is the parse_run status to record when ``outcome`` is
    FINAL (or when the retries run out); ``error`` is docparse's code, never document text."""

    def __init__(self, http_status: int, error: str, *, retry_after_s: int = 0) -> None:
        outcome, final_status = _ERRORS.get(http_status, _unlisted(http_status))
        if error == "encrypted":  # a password-protected PDF: final, and worth telling apart from damage
            final_status = "encrypted"
        super().__init__(f"docparse {http_status} {error}")
        self.http_status = http_status
        self.error = error
        self.outcome = outcome
        self.final_status = final_status
        self.retry_after_s = retry_after_s


def _unlisted(http_status: int) -> tuple[Outcome, str]:
    """A status outside the contract. A 4xx (401, 404, 429: a wrong URL, a proxy, a rate limit) says nothing
    about the file, so the run is released and the CLI stops; a 5xx is retried like 500."""
    client_error = HTTPStatus.BAD_REQUEST <= http_status < HTTPStatus.INTERNAL_SERVER_ERROR
    return (Outcome.WAIT, "failed") if client_error else (Outcome.RETRY, "failed")


@dataclass(frozen=True, slots=True)
class Engine:
    """What parsed it: docparse's engine object and config hash; ``engine_sha256`` names the engine."""

    engine: Mapping[str, Any]
    config_sha256: str

    @property
    def engine_sha256(self) -> str:
        canonical = json.dumps(self.engine, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
        return hashlib.sha256(canonical.encode()).hexdigest()


@dataclass(frozen=True, slots=True)
class ParseResult:
    schema_version: int
    engine: Engine
    status: Literal["ok", "partial"]
    paginated: bool
    page_count: int  # the file's pages; more than len(pages) when truncated
    truncated: bool
    pages: Sequence[TextPage]
    errors: Sequence[str]
    duration_ms: int


class Unpacker(Protocol):
    def unpack(self, data: BinaryIO, *, size: int, sha256: str, into: Path) -> None: ...


class Docparse(Protocol):
    def ready(self) -> bool: ...
    def version(self) -> Engine: ...
    def parse(
        self, data: BinaryIO, *, size: int, sha256: str, first_page: int = 1, max_pages: int = DEFAULT_MAX_PAGES
    ) -> ParseResult: ...


def parse_result(body: Mapping[str, Any]) -> ParseResult:
    """Read a docparse 200 body; a schema this client does not know is an error, not a guess."""
    if body.get("schema_version") != SCHEMA_VERSION:
        raise ValueError(f"docparse schema_version {body.get('schema_version')!r}, expected {SCHEMA_VERSION}")
    try:
        return _read(body)
    except (KeyError, TypeError) as error:  # a field missing or of the wrong shape: unreadable, not a crash
        raise ValueError(f"docparse response is missing or mistypes {error}") from None


def _clean(text: object) -> str:
    return str(text or "").replace("\x00", "")  # Postgres text cannot hold NUL; a PDF can


def _confidence(page: Mapping[str, Any]) -> float | None:
    value = page.get("ocr_confidence")
    if value is None:
        return None
    confidence = float(value)
    if not 0 <= confidence <= 1:
        raise ValueError(f"ocr_confidence {confidence} outside 0..1")
    return confidence


def _read(body: Mapping[str, Any]) -> ParseResult:
    pages = [
        TextPage(
            page_no=int(p["page_no"]),
            text=_clean(p.get("text")),
            markdown=_clean(p.get("markdown")),
            ocr=bool(p.get("ocr", False)),
            ocr_confidence=_confidence(p),
        )
        for p in body["pages"]
    ]
    return ParseResult(
        schema_version=SCHEMA_VERSION,
        engine=Engine(engine=dict(body["engine"]), config_sha256=str(body["config_sha256"])),
        status="ok" if body["status"] == "success" else "partial",
        paginated=bool(body["paginated"]),
        page_count=int(body["page_count"]),
        truncated=bool(body["truncated"]),
        pages=pages,
        errors=[str(e) for e in body.get("errors") or []],
        duration_ms=int(body.get("duration_ms") or 0),
    )


class DocparseSettings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_prefix="DOCPARSE_", extra="ignore")

    url: str
    timeout_s: int = 960  # docparse answers within 900 s (Docling stops at 870 s with a partial result)


class HttpDocparse:
    """docparse over HTTP, with the standard library: the body streams from the file object."""

    def __init__(self, base_url: str, *, timeout_s: int = 960) -> None:
        if not base_url.startswith(("http://", "https://")):
            raise ValueError("DOCPARSE_URL must be an http(s) URL")
        self._base = base_url.rstrip("/")  # every request below is built on it, so only http(s) is ever opened
        self._timeout = timeout_s

    @classmethod
    def from_settings(cls) -> "HttpDocparse":
        settings = DocparseSettings()  # type: ignore[call-arg]  # the URL comes from the environment
        return cls(settings.url, timeout_s=settings.timeout_s)

    def ready(self) -> bool:
        try:
            with urllib.request.urlopen(f"{self._base}/ready", timeout=10) as response:  # noqa: S310  # http(s) base, checked in __init__
                return bool(response.status == HTTPStatus.OK)
        except (urllib.error.URLError, TimeoutError):
            return False

    def version(self) -> Engine:
        version = urllib.request.Request(f"{self._base}/version")  # noqa: S310  # http(s) base, checked in __init__
        body = self._json(version, timeout=30)
        return Engine(engine=dict(body["engine"]), config_sha256=str(body["config_sha256"]))

    def parse(
        self, data: BinaryIO, *, size: int, sha256: str, first_page: int = 1, max_pages: int = DEFAULT_MAX_PAGES
    ) -> ParseResult:
        request = urllib.request.Request(  # noqa: S310  # http(s) base, checked in __init__
            f"{self._base}/parse?first_page={first_page}&max_pages={max_pages}",
            data=data,
            method="POST",
            headers={
                "Content-Type": "application/octet-stream",
                "Content-Length": str(size),
                "X-Content-SHA256": sha256,
            },
        )
        return parse_result(self._json(request, timeout=self._timeout))

    def unpack(self, data: BinaryIO, *, size: int, sha256: str, into: Path) -> None:
        """The archive's members, as docparse's ZIP written to ``into``; read it with ``unpack.open_unpacked``."""
        request = urllib.request.Request(  # noqa: S310  # http(s) base, checked in __init__
            f"{self._base}/unpack",
            data=data,
            method="POST",
            headers={
                "Content-Type": "application/octet-stream",
                "Content-Length": str(size),
                "X-Content-SHA256": sha256,
            },
        )
        with self._answer(request, timeout=self._timeout) as response, into.open("wb") as out:
            shutil.copyfileobj(response, out, 1 << 20)

    def _json(self, request: urllib.request.Request, *, timeout: int) -> Mapping[str, Any]:
        with self._answer(request, timeout=timeout) as response:
            body: Mapping[str, Any] = json.load(response)
            return body

    @contextmanager
    def _answer(self, request: urllib.request.Request, *, timeout: int) -> Iterator[http.client.HTTPResponse]:
        """The 200 response; any other answer, or none, as a DocparseError."""
        try:
            with urllib.request.urlopen(request, timeout=timeout) as response:  # noqa: S310  # http(s) base, checked in __init__
                yield response
        except urllib.error.HTTPError as error:
            raise _error(error) from None
        except TimeoutError:
            raise DocparseError(504, "client_timeout") from None
        except (urllib.error.URLError, http.client.HTTPException, OSError) as error:  # no HTTP answer at all
            raise DocparseError(UNREACHABLE, f"unreachable:{type(error).__name__}") from None


def _error(error: urllib.error.HTTPError) -> DocparseError:
    try:
        code = str(json.load(error).get("error", "unknown"))
    except (json.JSONDecodeError, AttributeError, ValueError):
        code = "unknown"
    retry_after = error.headers.get("Retry-After", "0") if error.headers else "0"
    return DocparseError(error.code, code, retry_after_s=int(retry_after) if retry_after.isdigit() else 0)
