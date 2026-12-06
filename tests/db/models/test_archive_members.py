"""HIF-173: archive members as document files. Every new CHECK and key rejects a bad row on real Postgres,
and the unpack's manifest is kept on its run. Synthetic data only."""

from typing import Any

import pytest
from sqlalchemy.orm import Session

from hif_db.models import Blob, Document, DocumentFile, Expediente, ParseRun, Project
from tests.db.models.test_blob import make_blob, rejects
from tests.db.models.test_document_text import stored_blob, stored_run

K1, K2 = "a" * 64, "b" * 64


@pytest.fixture
def archive(session: Session) -> DocumentFile:
    project = Project(key="seia:173", name="Synthetic")
    session.add(project)
    session.flush()
    expediente = Expediente(project_id=project.id, seia_id=173, name="Synthetic DIA")
    session.add(expediente)
    session.flush()
    document = Document(expediente_id=expediente.id, source_ref="evaluacion/1")
    session.add(document)
    session.flush()
    blob = stored_blob(session, "z")
    f = DocumentFile(document_id=document.id, storage="object-store", path="173/anexos.zip", blob_id=blob.id)
    session.add(f)
    session.flush()
    return f


@pytest.fixture
def unpack(session: Session, archive: DocumentFile) -> ParseRun:
    assert archive.blob_id is not None
    blob = session.get(Blob, archive.blob_id)
    assert blob is not None
    return stored_run(session, blob, manifest={"schema_version": 1, "complete": True, "members": []})


def member(archive: DocumentFile, run: ParseRun, key: str = K1, **overrides: Any) -> DocumentFile:
    f = DocumentFile(
        document_id=archive.document_id,
        storage="archive",
        path=f"file:{archive.id}!{key}",
        parent_file_id=archive.id,
        member_key=key,
        member_name="anexos/plano.pdf",
        extracted_by_parse_run_id=run.id,
        blob_id=archive.blob_id,
    )
    for name, value in overrides.items():
        setattr(f, name, value)
    return f


def test_a_member_is_stored_under_its_archive(session: Session, archive: DocumentFile, unpack: ParseRun) -> None:
    m = member(archive, unpack)
    session.add(m)
    session.flush()
    assert (m.parent_file_id, m.storage, m.retired_by_parse_run_id) == (archive.id, "archive", None)
    stored = session.get(ParseRun, unpack.id)
    assert stored is not None
    assert stored.manifest == {"schema_version": 1, "complete": True, "members": []}


def test_one_key_per_archive(session: Session, archive: DocumentFile, unpack: ParseRun) -> None:
    session.add(member(archive, unpack, K1))
    session.flush()
    rejects(session, member(archive, unpack, K1, path=f"file:{archive.id}!{K1}-again"))
    session.add(member(archive, unpack, K2))  # the same path with other bytes: another key
    session.flush()


@pytest.mark.parametrize(
    "overrides",
    [
        {"storage": "object-store"},  # a member is stored as an archive member
        {"member_key": None},
        {"extracted_by_parse_run_id": None},
        {"member_key": "NOT-HEX"},
        {"storage": "elsewhere"},
    ],
)
def test_a_malformed_member_is_rejected(
    session: Session, archive: DocumentFile, unpack: ParseRun, overrides: dict[str, Any]
) -> None:
    rejects(session, member(archive, unpack, **overrides))


def test_a_top_level_file_cannot_claim_archive_storage_or_a_key(session: Session, archive: DocumentFile) -> None:
    blob = make_blob("y")
    session.add(blob)
    session.flush()
    doc = archive.document_id
    rejects(session, DocumentFile(document_id=doc, blob_id=blob.id, storage="archive", path="x/1"))
    rejects(session, DocumentFile(document_id=doc, blob_id=blob.id, storage="object-store", path="x/2", member_key=K1))


def test_deleting_the_archive_file_takes_its_members(session: Session, archive: DocumentFile, unpack: ParseRun) -> None:
    m = member(archive, unpack)
    session.add(m)
    session.flush()
    session.delete(archive)
    session.flush()
    session.expunge(m)
    assert session.get(DocumentFile, m.id) is None
