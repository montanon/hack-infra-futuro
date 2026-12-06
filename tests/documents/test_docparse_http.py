"""HIF-104: the docparse client: how it reads answers, and over HTTP against a local stand-in server."""

import hashlib
import io
import json
import socket
import threading
from collections.abc import Iterator
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any, ClassVar

import pytest

from hif_documents.docparse import UNREACHABLE, DocparseError, Engine, HttpDocparse, Outcome, parse_result
from hif_documents.pages import TextPage

BODY = b"%PDF-1.7 synthetic"
OK = {
    "schema_version": 1,
    "engine": {"docling": "2.0"},
    "config_sha256": "c" * 64,
    "status": "success",
    "paginated": True,
    "page_count": 1,
    "truncated": False,
    "pages": [{"page_no": 1, "text": "texto", "markdown": "# texto", "ocr": False, "ocr_confidence": None}],
    "errors": [],
    "duration_ms": 3,
}


class Handler(BaseHTTPRequestHandler):
    answer: ClassVar[tuple[int, dict[str, object], dict[str, str]]] = (200, OK, {})
    seen: ClassVar[list[dict[str, object]]] = []

    def do_POST(self) -> None:
        body = self.rfile.read(int(self.headers["Content-Length"]))
        Handler.seen.append({"path": self.path, "sha": self.headers["X-Content-SHA256"], "body": body})
        self._reply()

    def do_GET(self) -> None:
        self._reply()

    def _reply(self) -> None:
        status, payload, headers = Handler.answer
        data = json.dumps(payload).encode()
        self.send_response(status)
        for name, value in headers.items():
            self.send_header(name, value)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, *_: object) -> None:  # keep test output quiet
        return


@pytest.fixture
def server() -> Iterator[str]:
    httpd = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    Handler.seen.clear()
    Handler.answer = (200, OK, {})
    yield f"http://127.0.0.1:{httpd.server_address[1]}"
    httpd.shutdown()
    httpd.server_close()


def test_parse_streams_the_bytes_with_their_hash_and_window(server: str) -> None:
    sha = hashlib.sha256(BODY).hexdigest()
    result = HttpDocparse(server).parse(io.BytesIO(BODY), size=len(BODY), sha256=sha, first_page=501, max_pages=500)
    assert Handler.seen == [{"path": "/parse?first_page=501&max_pages=500", "sha": sha, "body": BODY}]
    assert (result.status, result.pages[0].text) == ("ok", "texto")


def test_an_error_answer_carries_its_code_and_retry_after(server: str) -> None:
    Handler.answer = (
        HTTPStatus.SERVICE_UNAVAILABLE,
        {"error": "busy", "detail": "one parse at a time"},
        {"Retry-After": "7"},
    )
    with pytest.raises(DocparseError) as caught:
        HttpDocparse(server).parse(io.BytesIO(BODY), size=len(BODY), sha256="0" * 64)
    assert (caught.value.error, caught.value.outcome, caught.value.retry_after_s) == ("busy", Outcome.WAIT, 7)


def test_encrypted_is_final_with_its_own_status(server: str) -> None:
    Handler.answer = (HTTPStatus.BAD_REQUEST, {"error": "encrypted", "detail": ""}, {})
    with pytest.raises(DocparseError) as caught:
        HttpDocparse(server).parse(io.BytesIO(BODY), size=len(BODY), sha256="0" * 64)
    assert (caught.value.outcome, caught.value.final_status) == (Outcome.FINAL, "encrypted")


def test_version_and_ready(server: str) -> None:
    Handler.answer = (200, {"engine": {"docling": "2.0"}, "config_sha256": "c" * 64}, {})
    client = HttpDocparse(server)
    assert client.version().config_sha256 == "c" * 64
    assert client.ready()


def test_nobody_listening_is_unreachable_and_releases() -> None:
    with socket.socket() as s:  # a port that was free a moment ago: nothing listens there
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    client = HttpDocparse(f"http://127.0.0.1:{port}")
    assert not client.ready()
    with pytest.raises(DocparseError) as caught:
        client.parse(io.BytesIO(BODY), size=len(BODY), sha256="0" * 64)
    assert (caught.value.http_status, caught.value.outcome) == (UNREACHABLE, Outcome.WAIT)


def test_only_http_urls_are_accepted() -> None:
    with pytest.raises(ValueError, match="http"):
        HttpDocparse("file:///etc/passwd")


def test_the_response_body_is_read_into_pages() -> None:
    body = {
        "schema_version": 1,
        "engine": {"docling": "2.0"},
        "config_sha256": "c" * 64,
        "status": "success",
        "paginated": True,
        "page_count": 9,
        "truncated": True,
        "pages": [{"page_no": 1, "text": "a", "markdown": "# a", "ocr": True, "ocr_confidence": 0.5}],
        "errors": [],
        "duration_ms": 7,
        "source": {"sha256": "0" * 64, "bytes": 1, "media_type": "application/pdf"},
        "document": None,
    }
    parsed = parse_result(body)
    assert (parsed.status, parsed.page_count, parsed.truncated) == ("ok", 9, True)
    assert parsed.pages == [TextPage(1, "a", "# a", ocr=True, ocr_confidence=0.5)]
    assert parsed.engine.engine_sha256 == Engine({"docling": "2.0"}, "c" * 64).engine_sha256
    with pytest.raises(ValueError, match="schema_version"):
        parse_result({**body, "schema_version": 2})


@pytest.mark.parametrize(
    ("http_status", "outcome"), [(400, "final"), (408, "retry"), (503, "wait"), (504, "retry"), (599, "retry")]
)
def test_each_docparse_status_says_what_to_do(http_status: int, outcome: str) -> None:
    assert DocparseError(http_status, "x").outcome.value == outcome


@pytest.mark.parametrize(
    "page",
    [{"page_no": 1, "text": "a", "ocr": True, "ocr_confidence": 1.5}, {"text": "no page number"}],
    ids=["confidence-out-of-range", "missing-field"],
)
def test_an_unreadable_page_is_a_value_error(page: dict[str, Any]) -> None:
    body = {
        "schema_version": 1,
        "engine": {},
        "config_sha256": "c" * 64,
        "status": "success",
        "paginated": True,
        "page_count": 1,
        "truncated": False,
        "pages": [page],
    }
    with pytest.raises(ValueError, match=r"docparse|ocr_confidence"):
        parse_result(body)


def test_nul_characters_are_dropped_from_page_text() -> None:
    body = {
        "schema_version": 1,
        "engine": {},
        "config_sha256": "c" * 64,
        "status": "success",
        "paginated": True,
        "page_count": 1,
        "truncated": False,
        "pages": [{"page_no": 1, "text": "a\x00b", "markdown": "\x00"}],
    }
    assert parse_result(body).pages[0] == TextPage(1, "ab", "")
