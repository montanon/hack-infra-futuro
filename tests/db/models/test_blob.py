"""HIF-104: content-addressed blobs. Every CHECK and key rejects a bad row on real Postgres, and a document
file's link to a blob is restricted. Synthetic data only."""

from datetime import UTC, datetime
from hashlib import sha256 as sha
from typing import Any

import pytest
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from sqlmodel import SQLModel

from hif_db.models import Blob, Document, DocumentFile, Expediente, Project
from hif_db.repositories import BlobRepository


def rejects(session: Session, *rows: SQLModel) -> None:
    savepoint = session.begin_nested()
    session.add_all(rows)
    with pytest.raises(IntegrityError):
        session.flush()
    savepoint.rollback()


def make_blob(seed: str = "a", **overrides: Any) -> Blob:
    digest = sha(seed.encode()).hexdigest()
    blob = Blob(
        sha256=digest,
        key=f"blobs/sha256/{digest[:2]}/{digest[2:4]}/{digest}",
        bytes=12,
        content_type="application/pdf",
        etag='"abc-2"',
    )
    for name, value in overrides.items():
        setattr(blob, name, value)
    return blob


@pytest.fixture
def document(session: Session) -> Document:
    project = Project(key="seia:1", name="Synthetic")
    session.add(project)
    session.flush()
    e = Expediente(project_id=project.id, seia_id=1, name="Synthetic DIA")
    session.add(e)
    session.flush()
    d = Document(expediente_id=e.id, source_ref="evaluacion/1")
    session.add(d)
    session.flush()
    return d


def test_a_valid_blob_inserts_with_defaults(session: Session) -> None:
    b = make_blob()
    session.add(b)
    session.flush()
    session.refresh(b)
    assert b.id > 0
    assert b.version_id == ""
    assert b.verified_at is not None


def test_each_check_rejects_a_bad_row(session: Session) -> None:
    rejects(session, make_blob(sha256="XYZ" + "0" * 61))
    rejects(session, make_blob(sha256="A" * 64))
    rejects(session, make_blob(bytes=-1))
    rejects(session, make_blob(key="blobs/sha256/aa/" + "0" * 64))
    rejects(session, make_blob(key="other/" + sha(b"a").hexdigest()))
    other = sha(b"b").hexdigest()
    rejects(session, make_blob(key=f"blobs/sha256/{other[:2]}/{other[2:4]}/{other}"))  # another blob's address
    rejects(session, make_blob(content_type="application/x-unknown"))


def test_sha256_and_key_are_unique(session: Session) -> None:
    session.add(make_blob("a"))
    session.flush()
    rejects(session, make_blob("a"))
    other = make_blob("b", key=make_blob("a").key)
    rejects(session, other)


def test_upsert_on_sha256_is_idempotent_and_keeps_the_first_verification(session: Session) -> None:
    repo = BlobRepository(session)
    first = repo.upsert_many([make_blob()])
    assert (first.inserted, first.updated, first.unchanged) == (1, 0, 0)
    again = repo.upsert_many([make_blob()])
    assert (again.inserted, again.updated, again.unchanged) == (0, 0, 1)
    when = datetime(2026, 12, 6, 12, 0, tzinfo=UTC)
    changed = repo.upsert_many([make_blob(etag='"def-3"', verified_at=when)])
    assert changed.updated == 1
    stored = repo.by_sha256(make_blob().sha256)
    assert stored is not None
    session.refresh(stored)
    assert stored.etag == '"def-3"'
    assert stored.verified_at != when  # first verification kept
    assert repo.by_sha256("0" * 64) is None


def test_document_file_blob_must_exist_and_is_restricted(session: Session, document: Document) -> None:
    rejects(session, DocumentFile(document_id=document.id, storage="object-store", path="k", blob_id=999_999))
    b = make_blob()
    session.add(b)
    session.flush()
    session.add(DocumentFile(document_id=document.id, storage="object-store", path="k", blob_id=b.id))
    session.flush()
    savepoint = session.begin_nested()
    session.delete(b)
    with pytest.raises(IntegrityError):
        session.flush()
    savepoint.rollback()


def test_a_file_without_a_blob_is_allowed(session: Session, document: Document) -> None:
    session.add(DocumentFile(document_id=document.id, storage="seia-url", path="https://example.invalid/f"))
    session.flush()


def test_original_name_round_trips_unicode(session: Session, document: Document) -> None:
    name = "Declaración_N°1.pdf"
    f = DocumentFile(document_id=document.id, storage="seed", path="a.pdf", original_name=name)
    session.add(f)
    session.flush()
    session.expire(f)
    assert f.original_name == name
