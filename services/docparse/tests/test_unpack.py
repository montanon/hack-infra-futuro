"""Unpacking untrusted archives into members (HIF-153). Synthetic archives only."""

import hashlib
import io
import json
import shutil
import stat
import subprocess
import tarfile
import zipfile
from collections.abc import Iterator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from hif_docparse import sniff, unpack
from hif_docparse.engine import EncryptedError, UnparseableError
from hif_docparse.leg import Leg
from hif_docparse.samples import text_pdf
from hif_docparse.server import build_app
from tests.conftest import settings, wait_until

PDF = text_pdf([["Anexo 3.3"]])
LIMITS = unpack.Limits(max_total_bytes=10 * 1024 * 1024, max_entries=50, max_member_bytes=2 * 1024 * 1024)


def zip_bytes(entries: dict[str, bytes], *, encrypt: str = "", link: str = "") -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for name, data in entries.items():
            info = zipfile.ZipInfo(name)
            info.compress_type = zipfile.ZIP_DEFLATED
            if name == link:
                info.external_attr = (stat.S_IFLNK | 0o777) << 16
            archive.writestr(info, data)
    raw = bytearray(buffer.getvalue())
    if encrypt:  # zipfile cannot write encrypted entries: set the flag in every header, which readers trust
        for signature, offset in ((b"PK\x03\x04", 6), (b"PK\x01\x02", 8)):
            start = raw.find(signature)
            while start != -1:
                raw[start + offset] |= 0x1
                start = raw.find(signature, start + 4)
    return bytes(raw)


def run(tmp_path: Path, data: bytes, limits: unpack.Limits = LIMITS) -> unpack.Result:
    tmp_path.mkdir(parents=True, exist_ok=True)
    path = tmp_path / "archive"
    path.write_bytes(data)
    kind = sniff.archive_kind(path)
    assert kind is not None
    return unpack.unpack(path, kind, tmp_path / "out", limits)


def by_path(result: unpack.Result) -> dict[str, unpack.Member]:
    return {member.path: member for member in result.members}


def test_supported_members_are_kept_by_sha256_and_the_rest_listed(tmp_path: Path) -> None:
    result = run(
        tmp_path,
        zip_bytes(
            {
                "Anexo 3.3/plano.pdf": PDF,
                "copia/plano.pdf": PDF,
                "capa.shp": b"\x00\x00\x27\x0a",
                "setup.exe": b"MZ\x90",
            }
        ),
    )
    members = by_path(result)
    sha = hashlib.sha256(PDF).hexdigest()
    assert members["Anexo 3.3/plano.pdf"].included
    assert members["Anexo 3.3/plano.pdf"].sha256 == sha
    assert members["Anexo 3.3/plano.pdf"].media_type == "application/pdf"
    assert members["copia/plano.pdf"].included  # the same bytes under two names: one file, two entries
    assert [p.name for p in (tmp_path / "out" / "members").iterdir()] == [sha]
    assert not members["capa.shp"].included
    assert members["setup.exe"].skipped_reason == "unsupported format"
    assert result.complete


def test_cp437_names_are_decoded() -> None:
    assert unpack.normalize("Anexo 3.3/Puntos de intersecci\u00f3n.kmz") == "Anexo 3.3/Puntos de intersección.kmz"


@pytest.mark.parametrize(
    "name", ["../evil.pdf", "/etc/evil.pdf", "a/../../evil.pdf", "C:/evil.pdf", "./", "bad\udcffname.pdf"]
)
def test_no_entry_escapes(name: str) -> None:
    assert unpack.normalize(name) is None


def test_unsafe_names_and_links_are_listed_never_written(tmp_path: Path) -> None:
    result = run(
        tmp_path, zip_bytes({"../evil.pdf": PDF, "enlace.pdf": b"/etc/passwd", "ok.pdf": PDF}, link="enlace.pdf")
    )
    reasons = {member.path: member.skipped_reason for member in result.members}
    assert reasons == {"../evil.pdf": "unsafe path", "enlace.pdf": "not a regular file", "ok.pdf": None}
    assert not (tmp_path / "evil.pdf").exists()


def test_an_encrypted_zip_is_refused(tmp_path: Path) -> None:
    with pytest.raises(EncryptedError):
        run(tmp_path, zip_bytes({"a.pdf": PDF}, encrypt="a.pdf"))


def test_a_bomb_stops_at_the_limit(tmp_path: Path) -> None:
    zeros = b"\x00" * (3 * 1024 * 1024)
    with pytest.raises(unpack.TooLargeError):
        run(tmp_path, zip_bytes({f"z{i}.bin": zeros for i in range(5)}), unpack.Limits(max_total_bytes=5 * 1024 * 1024))
    with pytest.raises(unpack.TooLargeError):
        run(tmp_path / "b", zip_bytes({f"f{i}.txt": b"x" for i in range(60)}))


def test_a_member_over_the_size_limit_is_skipped(tmp_path: Path) -> None:
    result = run(tmp_path, zip_bytes({"big.pdf": PDF + b"\x00" * (3 * 1024 * 1024), "ok.pdf": PDF}))
    assert by_path(result)["big.pdf"].skipped_reason == "member too large"
    assert by_path(result)["ok.pdf"].included


def test_nested_archives_unpack_to_the_depth_limit(tmp_path: Path) -> None:
    level3 = zip_bytes({"hondo.pdf": PDF})
    level2 = zip_bytes({"c.zip": level3, "medio.pdf": text_pdf([["medio"]])})
    level1 = zip_bytes({"b.zip": level2})
    result = run(tmp_path, level1, unpack.Limits(max_depth=2))
    members = by_path(result)
    assert members["b.zip"].skipped_reason == "archive: its entries follow"
    assert members["b.zip/medio.pdf"].included
    assert members["b.zip/c.zip"].skipped_reason == "nested archive past the depth limit"
    assert "b.zip/c.zip/hondo.pdf" not in members


def test_a_bad_nested_archive_is_one_skipped_member(tmp_path: Path) -> None:
    outer = zip_bytes(
        {
            "roto.zip": b"PK\x03\x04 truncated",
            "cifrado.zip": zip_bytes({"x.pdf": PDF}, encrypt="x.pdf"),
            "ok.pdf": PDF,
        }
    )
    result = run(tmp_path, outer)
    members = by_path(result)
    assert members["roto.zip"].skipped_reason == "nested archive damaged"
    assert members["cifrado.zip"].skipped_reason == "nested archive encrypted"
    assert members["ok.pdf"].included
    assert not result.complete


def test_office_documents_and_kmz_are_documents_not_archives(tmp_path: Path) -> None:
    path = tmp_path / "x"
    path.write_bytes(zip_bytes({"word/document.xml": b"<w/>"}))
    assert sniff.archive_kind(path) is None
    path.write_bytes(zip_bytes({"doc.kml": b"<kml/>"}))
    assert sniff.archive_kind(path) is None
    path.write_bytes(PDF)
    assert sniff.archive_kind(path) is None


def test_a_damaged_zip_is_unparseable(tmp_path: Path) -> None:
    with pytest.raises(UnparseableError):
        run(tmp_path, b"PK\x03\x04 not really a zip")


bsdtar = pytest.mark.skipif(shutil.which("bsdtar") is None, reason="needs bsdtar (libarchive)")


@bsdtar
def test_a_7z_goes_through_libarchive(tmp_path: Path) -> None:
    source = tmp_path / "src"
    (source / "Anexo").mkdir(parents=True)
    (source / "Anexo" / "plano.pdf").write_bytes(PDF)
    (source / "Anexo" / "notas.txt").write_bytes(b"texto")
    archive = tmp_path / "a.7z"
    subprocess.run(["bsdtar", "--format", "7zip", "-cf", str(archive), "-C", str(source), "Anexo"], check=True)
    result = run(tmp_path / "w", archive.read_bytes())
    members = by_path(result)
    assert members["Anexo/plano.pdf"].included
    assert members["Anexo/notas.txt"].skipped_reason == "unsupported format"


def seven_z_from_tar(tmp_path: Path, members: list[tuple[str, bytes, int]]) -> bytes:
    """A 7z made from a tar, so entries can carry names and modes a real file system would not allow."""
    tar = tmp_path / "in.tar"
    with tarfile.open(tar, "w") as archive:
        for name, data, mode in members:
            info = tarfile.TarInfo(name)
            info.size, info.mode = len(data), mode
            archive.addfile(info, io.BytesIO(data))
    seven = tmp_path / "out.7z"
    subprocess.run(["bsdtar", "--format", "7zip", "-cf", str(seven), f"@{tar}"], check=True)
    return seven.read_bytes()


@bsdtar
def test_a_mode_000_member_is_read(tmp_path: Path) -> None:
    result = run(tmp_path / "w", seven_z_from_tar(tmp_path, [("cerrado.pdf", PDF, 0)]))
    assert by_path(result)["cerrado.pdf"].included


@bsdtar
def test_thousands_of_refused_entries_do_not_hang_bsdtar(tmp_path: Path) -> None:
    entries = [(f"../fuera{i:04}.txt", b"x", 0o644) for i in range(3000)] + [("ok.pdf", PDF, 0o644)]
    limits = unpack.Limits(timeout_s=60)
    result = run(tmp_path / "w", seven_z_from_tar(tmp_path, entries), limits)
    assert by_path(result)["ok.pdf"].included
    assert not result.complete  # bsdtar refused the ".." entries; they are not listed


@pytest.fixture
def client() -> Iterator[TestClient]:
    config = settings()
    with TestClient(build_app(config, Leg(config))) as test_client:
        wait_until(lambda: test_client.get("/ready").status_code == 200)
        yield test_client


def test_unpack_answers_a_zip_with_the_manifest_first(client: TestClient) -> None:
    archive = zip_bytes({"Anexo/plano.pdf": PDF, "capa.shp": b"\x00\x00\x27\x0a"})
    response = client.post(
        "/unpack", content=archive, headers={"X-Content-SHA256": hashlib.sha256(archive).hexdigest()}
    )
    assert response.status_code == 200
    assert response.headers["content-type"] == "application/zip"
    with zipfile.ZipFile(io.BytesIO(response.content)) as bundle:
        names = bundle.namelist()
        assert names[0] == "manifest.json"
        manifest = json.loads(bundle.read("manifest.json"))
        sha = hashlib.sha256(PDF).hexdigest()
        assert names[1:] == [f"members/{sha}"]
        assert bundle.read(f"members/{sha}") == PDF
        assert all(info.compress_type == zipfile.ZIP_STORED for info in bundle.infolist())
    assert manifest["source"]["media_type"] == "application/zip"
    assert manifest["docparse_output"] == "4"
    assert [(m["path"], m["included"]) for m in manifest["members"]] == [("Anexo/plano.pdf", True), ("capa.shp", False)]


def test_unpack_leaves_no_scratch(tmp_path: Path) -> None:
    config = settings(work_dir=str(tmp_path))
    (tmp_path / "docparse-unpack-stale").mkdir()
    with TestClient(build_app(config, Leg(config))) as test_client:
        assert test_client.post("/unpack", content=zip_bytes({"a.pdf": PDF})).status_code == 200
        assert test_client.post("/unpack", content=b"PK\x03\x04 broken").status_code == 400
    assert not list(tmp_path.glob("docparse-unpack-*"))


@pytest.mark.parametrize(
    ("body", "status", "error"),
    [
        (PDF, 415, "unsupported_format"),
        (zip_bytes({"a.pdf": PDF}, encrypt="a.pdf"), 400, "encrypted"),
        (b"PK\x03\x04 broken", 400, "unparseable"),
    ],
)
def test_unpack_failures(client: TestClient, body: bytes, status: int, error: str) -> None:
    response = client.post("/unpack", content=body)
    assert response.status_code == status
    assert response.json()["error"] == error
