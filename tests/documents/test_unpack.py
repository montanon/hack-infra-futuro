"""HIF-173: docparse's /unpack answer, read and checked, and the call over HTTP against a local stand-in."""

import hashlib
import io
import json
import threading
import zipfile
from collections.abc import Iterator, Mapping, Sequence
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, ClassVar

import pytest

from hif_documents.docparse import DocparseError, HttpDocparse, Outcome
from hif_documents.unpack import Member, UnpackError, open_unpacked, read_manifest

PDF = b"%PDF-1.7 plano sintetico"
JPEG = b"\xff\xd8\xff synthetic photo"
CONFIG = "c" * 64


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def entry(
    path: str, data: bytes | None, *, skipped: str | None = None, media: str = "application/pdf"
) -> dict[str, Any]:
    """A manifest row: an included member when ``data`` is given, else a skipped one."""
    return {
        "path": path,
        "bytes": len(data or b""),
        "sha256": sha(data) if data is not None else "0" * 64,
        "media_type": media,
        "parseable": data is not None,
        "included": data is not None,
        "skipped_reason": skipped,
    }


def manifest(rows: Sequence[Mapping[str, Any]], *, complete: bool = True, output: str = "4") -> dict[str, Any]:
    return {
        "schema_version": 1,
        "source": {"sha256": "s" * 64, "bytes": 1, "media_type": "application/zip"},
        "docparse_output": output,
        "config_sha256": CONFIG,
        "complete": complete,
        "members": list(rows),
    }


def answer(body: Mapping[str, Any], members: Sequence[bytes], *, first: str = "manifest.json") -> bytes:
    """docparse's ZIP: the manifest first, then each distinct member under its hash, stored."""
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w", zipfile.ZIP_STORED) as z:
        z.writestr(first, json.dumps(body))
        for data in {sha(m): m for m in members}.values():
            z.writestr(f"members/{sha(data)}", data)
    return out.getvalue()


def written(tmp_path: Path, data: bytes) -> Path:
    path = tmp_path / "unpack.zip"
    path.write_bytes(data)
    return path


def test_a_member_is_told_apart_by_path_and_bytes() -> None:
    one = Member("a/plano.pdf", 1, sha(PDF), "application/pdf", True, True, None)
    other_bytes = Member("a/plano.pdf", 1, sha(JPEG), "application/pdf", True, True, None)
    other_path = Member("b/plano.pdf", 1, sha(PDF), "application/pdf", True, True, None)
    assert len({one.key, other_bytes.key, other_path.key}) == 3
    assert one.key == hashlib.sha256(f"a/plano.pdf\x00{sha(PDF)}".encode()).hexdigest()


def test_the_manifest_and_members_are_read_and_hashed(tmp_path: Path) -> None:
    body = manifest(
        [
            entry("anexos/plano.pdf", PDF),
            entry("anexos/plano.pdf", JPEG, media="image/jpeg"),  # the same path twice
            entry("fotos.zip/foto.jpg", JPEG, media="image/jpeg"),  # a nested archive's entry
            entry("setup.exe", None, skipped="unsupported format"),
        ]
    )
    with open_unpacked(written(tmp_path, answer(body, [PDF, JPEG]))) as unpacked:
        m = unpacked.manifest
        assert (m.complete, m.engine.config_sha256) == (True, CONFIG)
        assert m.engine.engine == {"docparse_output": "4", "operation": "unpack"}
        assert [x.path for x in m.included] == ["anexos/plano.pdf", "anexos/plano.pdf", "fotos.zip/foto.jpg"]
        assert m.raw == body
        with unpacked.member(sha(PDF)) as data:
            assert data.read() == PDF


def test_an_unpack_engine_never_shares_a_key_with_a_parse_engine() -> None:
    m = read_manifest(manifest([]))
    assert m.engine.engine_sha256 != read_manifest(manifest([], output="5")).engine.engine_sha256
    assert "operation" in m.engine.engine


@pytest.mark.parametrize(
    ("data", "match"),
    [
        (answer(manifest([entry("a.pdf", PDF)]), []), "not sent"),
        (answer(manifest([entry("a.pdf", PDF)]), [PDF], first="other.json"), "does not start with"),
        (answer({**manifest([]), "schema_version": 2}, []), "schema_version"),
        (answer({"schema_version": 1, "members": []}, []), "missing"),
        (b"not a zip", "not a ZIP"),
    ],
)
def test_an_answer_that_breaks_the_contract_is_refused(tmp_path: Path, data: bytes, match: str) -> None:
    with pytest.raises(UnpackError, match=match), open_unpacked(written(tmp_path, data)):
        pass


def test_a_member_whose_bytes_do_not_match_its_name_is_refused(tmp_path: Path) -> None:
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w") as z:
        z.writestr("manifest.json", json.dumps(manifest([entry("a.pdf", PDF)])))
        z.writestr(f"members/{sha(PDF)}", JPEG)  # swapped bytes
    with pytest.raises(UnpackError, match="does not hash"), open_unpacked(written(tmp_path, out.getvalue())):
        pass


def test_an_unexpected_entry_is_refused(tmp_path: Path) -> None:
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w") as z:
        z.writestr("manifest.json", json.dumps(manifest([])))
        z.writestr("../escape.txt", b"x")
    with pytest.raises(UnpackError, match="unexpected"), open_unpacked(written(tmp_path, out.getvalue())):
        pass


class Handler(BaseHTTPRequestHandler):
    answer: ClassVar[tuple[int, bytes, dict[str, str]]] = (200, b"", {})
    seen: ClassVar[list[dict[str, object]]] = []

    def do_POST(self) -> None:
        body = self.rfile.read(int(self.headers["Content-Length"]))
        Handler.seen.append({"path": self.path, "sha": self.headers["X-Content-SHA256"], "body": body})
        status, data, headers = Handler.answer
        self.send_response(status)
        for name, value in headers.items():
            self.send_header(name, value)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, *_: object) -> None:
        return


@pytest.fixture
def server() -> Iterator[str]:
    httpd = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    Handler.seen.clear()
    yield f"http://127.0.0.1:{httpd.server_address[1]}"
    httpd.shutdown()
    httpd.server_close()


def test_unpack_posts_the_bytes_and_writes_the_zip(server: str, tmp_path: Path) -> None:
    archive = b"PK\x03\x04 synthetic archive"
    body = answer(manifest([entry("a.pdf", PDF)]), [PDF])
    Handler.answer = (200, body, {"Content-Type": "application/zip"})
    into = tmp_path / "out.zip"

    HttpDocparse(server).unpack(io.BytesIO(archive), size=len(archive), sha256=sha(archive), into=into)

    assert Handler.seen == [{"path": "/unpack", "sha": sha(archive), "body": archive}]
    assert into.read_bytes() == body


ErrorCase = tuple[int, str, dict[str, str], Outcome, str]  # status, docparse's code, headers, outcome, final


@pytest.mark.parametrize(
    "case",
    [
        (413, "too_large", {}, Outcome.FINAL, "too_large"),
        (415, "unsupported", {}, Outcome.FINAL, "unsupported"),
        (400, "encrypted", {}, Outcome.FINAL, "encrypted"),
        (400, "unparseable", {}, Outcome.FINAL, "failed"),
        (504, "timeout", {}, Outcome.RETRY, "failed"),
        (503, "busy", {"Retry-After": "40"}, Outcome.WAIT, "failed"),
    ],
)
def test_unpack_errors_map_like_parse(server: str, tmp_path: Path, case: ErrorCase) -> None:
    status, error, headers, outcome, final = case
    Handler.answer = (status, json.dumps({"error": error, "detail": "x"}).encode(), headers)
    with pytest.raises(DocparseError) as raised:
        HttpDocparse(server).unpack(io.BytesIO(b"PK"), size=2, sha256=sha(b"PK"), into=tmp_path / "out.zip")
    assert (raised.value.outcome, raised.value.final_status) == (outcome, final)
    assert raised.value.retry_after_s == (40 if status == 503 else 0)
