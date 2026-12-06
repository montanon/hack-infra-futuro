"""Uploading data/seia's files and recording their blobs (HIF-104), on real Postgres with an in-memory store.

Synthetic files only: a fake index with made-up expedientes, written to a temporary directory.
"""

import csv
import hashlib
import io
import zipfile
from collections.abc import Iterator
from pathlib import Path

import pytest
from sqlalchemy import delete, select
from sqlalchemy.engine import Engine
from sqlmodel import col

from hif_db.models import Blob
from hif_db.service import DatabaseService
from hif_documents.seia_import import import_seia, lfs_pointer, read_index
from hif_documents.sniff import sniff
from hif_documents.storage import MemoryObjectStore, blob_key

PDF = b"%PDF-1.7\n1 0 obj << >> endobj\ntrailer << >>\n%%EOF\n"
XML = b'<?xml version="1.0" encoding="ISO-8859-1"?><Documento/>'


@pytest.fixture
def db(engine: Engine) -> Iterator[DatabaseService]:
    service = DatabaseService(engine=engine)
    yield service
    with service.transaction() as s:
        s.execute(delete(Blob))


def write_tree(
    root: Path,
    files: dict[str, tuple[str, bytes]],
    *,
    lie: dict[str, str] | None = None,
) -> None:
    """``files`` maps a path to (expediente, content); ``lie`` overrides the sha256 the index lists."""
    lie = lie or {}
    with (root / "index.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(
            [
                "expediente",
                "part",
                "row",
                "doc_type",
                "date",
                "tier",
                "path",
                "bytes",
                "sha256",
            ]
        )
        for path, (expediente, content) in files.items():
            target = root / path
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(content)
            sha = lie.get(path, hashlib.sha256(content).hexdigest())
            w.writerow(
                [
                    expediente,
                    "evaluacion",
                    "r",
                    "t",
                    "01/01/2020 00:00:00",
                    "1",
                    path,
                    len(content),
                    sha,
                ]
            )


def blobs(db: DatabaseService) -> dict[str, str]:
    with db.read() as s:
        return dict(s.execute(select(col(Blob.sha256), col(Blob.content_type))).all())


def test_files_are_uploaded_once_and_recorded_as_blobs(tmp_path: Path, db: DatabaseService) -> None:
    write_tree(
        tmp_path,
        {
            "docs/1/evaluacion/001/cap1.pdf": ("1", PDF),
            "docs/1/evaluacion/001/doc.xml": ("1", XML),
            "docs/1/evaluacion/002/copia.pdf": (
                "1",
                PDF,
            ),  # the same bytes under another row
        },
    )
    store = MemoryObjectStore()
    report = import_seia(tmp_path, store, db)
    assert (
        report.uploaded,
        report.blobs_inserted,
        report.missing,
        report.mismatched,
    ) == (2, 2, [], [])
    pdf_sha = hashlib.sha256(PDF).hexdigest()
    assert blobs(db) == {
        pdf_sha: "application/pdf",
        hashlib.sha256(XML).hexdigest(): "application/xml",
    }
    with store.open(blob_key(pdf_sha)) as f:
        assert f.read() == PDF  # the whole file, byte for byte


def test_a_second_run_uploads_nothing_and_inserts_nothing(tmp_path: Path, db: DatabaseService) -> None:
    write_tree(tmp_path, {"docs/1/a.pdf": ("1", PDF), "docs/1/b.xml": ("1", XML)})
    store = MemoryObjectStore()
    import_seia(tmp_path, store, db)
    again = import_seia(tmp_path, store, db)
    assert (
        again.uploaded,
        again.already_stored,
        again.blobs_inserted,
        again.blobs_updated,
    ) == (0, 2, 0, 0)


def test_a_file_that_differs_from_the_index_is_reported_not_stored(tmp_path: Path, db: DatabaseService) -> None:
    write_tree(tmp_path, {"docs/1/a.pdf": ("1", PDF)}, lie={"docs/1/a.pdf": "0" * 64})
    store = MemoryObjectStore()
    report = import_seia(tmp_path, store, db)
    assert (report.mismatched, report.uploaded) == (["docs/1/a.pdf"], 0)
    assert blobs(db) == {}


def test_an_index_row_that_hashed_the_lfs_pointer_still_checks_the_file(tmp_path: Path, db: DatabaseService) -> None:
    pointer = lfs_pointer(hashlib.sha256(PDF).hexdigest(), len(PDF))
    write_tree(tmp_path, {"docs/1/a.pdf": ("1", PDF), "docs/1/b.pdf": ("1", PDF + b"x")})
    rows = (tmp_path / "index.csv").read_text(encoding="utf-8").splitlines()
    rows[1] = rows[1].rsplit(",", 2)[0] + f",{len(pointer)},{hashlib.sha256(pointer).hexdigest()}"
    other = lfs_pointer(hashlib.sha256(b"other").hexdigest(), 5)  # a pointer to some other content
    rows[2] = rows[2].rsplit(",", 2)[0] + f",{len(other)},{hashlib.sha256(other).hexdigest()}"
    (tmp_path / "index.csv").write_text("\n".join(rows) + "\n", encoding="utf-8")
    report = import_seia(tmp_path, MemoryObjectStore(), db)
    assert report.indexed_as_lfs_pointer == ["docs/1/a.pdf"]
    assert report.mismatched == ["docs/1/b.pdf"]
    assert list(blobs(db)) == [hashlib.sha256(PDF).hexdigest()]


def test_an_unfetched_lfs_pointer_on_disk_is_never_uploaded(tmp_path: Path, db: DatabaseService) -> None:
    pointer = lfs_pointer(hashlib.sha256(PDF).hexdigest(), len(PDF))
    write_tree(tmp_path, {"docs/1/a.pdf": ("1", pointer)})  # even when the index hashed that very pointer
    report = import_seia(tmp_path, MemoryObjectStore(), db)
    assert (report.unfetched_lfs, report.uploaded) == (["docs/1/a.pdf"], 0)
    assert blobs(db) == {}


def test_a_listed_file_missing_on_disk_is_reported(tmp_path: Path, db: DatabaseService) -> None:
    write_tree(tmp_path, {"docs/1/a.pdf": ("1", PDF)})
    (tmp_path / "docs/1/a.pdf").unlink()
    report = import_seia(tmp_path, MemoryObjectStore(), db)
    assert (report.missing, report.uploaded) == (["docs/1/a.pdf"], 0)


def test_one_expediente_only(tmp_path: Path, db: DatabaseService) -> None:
    write_tree(tmp_path, {"docs/1/a.pdf": ("1", PDF), "docs/2/b.xml": ("2", XML)})
    report = import_seia(tmp_path, MemoryObjectStore(), db, expedientes=["2"])
    assert report.uploaded == 1
    assert list(blobs(db).values()) == ["application/xml"]


def test_the_index_lists_each_content_once(tmp_path: Path) -> None:
    write_tree(tmp_path, {"docs/1/a.pdf": ("1", PDF), "docs/1/b.pdf": ("1", PDF)})
    assert [str(f.path) for f in read_index(tmp_path)] == ["docs/1/a.pdf"]


def _zip(names: list[str]) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        for name in names:
            z.writestr(name, b"x")
    return buf.getvalue()


@pytest.mark.parametrize(
    ("content", "suffix", "expected"),
    [
        (PDF, ".PDF", "application/pdf"),
        (XML, ".xml", "application/xml"),
        (b"<!DOCTYPE html><html></html>", ".html", "text/html"),
        (b"\xef\xbb\xbf<html><body></body></html>", ".htm", "text/html"),
        (b"Rar!\x1a\x07\x01\x00rest", ".rar", "application/vnd.rar"),
        (_zip(["anexos/plano.pdf"]), ".zip", "application/zip"),
        (
            _zip(["[Content_Types].xml", "xl/workbook.xml"]),
            ".xlsx",
            "application/vnd.openxmlformats-officedocument",
        ),
        (
            _zip(["mimetype", "content.xml"]),
            ".odt",
            "application/vnd.oasis.opendocument",
        ),
        (_zip(["doc.kml"]), ".kmz", "application/vnd.google-earth.kmz"),
        (b"\x89PNG\r\n\x1a\nrest", ".png", "image/png"),
        (b"a\tb\n1\t2\n", ".tsv", "text/tab-separated-values"),
        (b"notas del expediente\n", ".txt", "text/plain"),
        (b"MZ\x90\x00\x03\x00\x00\x00", ".exe", "application/octet-stream"),
        (b"PK\x03\x04not really a zip", ".zip", "application/octet-stream"),
    ],
)
def test_the_type_comes_from_the_bytes(tmp_path: Path, content: bytes, suffix: str, expected: str) -> None:
    path = tmp_path / f"f{suffix}"
    path.write_bytes(content)
    assert sniff(path) == expected
