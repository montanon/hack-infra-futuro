"""HIF-173: an archive's unpack run stores its members as blobs and member files (docparse faked).

Real Postgres, in-memory object store, synthetic bytes and names: no personal data, no docparse container.
"""

from collections.abc import Iterator, Sequence
from datetime import timedelta
from pathlib import Path
from typing import Any, BinaryIO

import pytest
from sqlalchemy import delete, select, update
from sqlalchemy.engine import Engine as SAEngine
from sqlmodel import col

from hif_db.models import Blob, Document, DocumentFile, Expediente, ParseRun, Project
from hif_db.service import DatabaseService
from hif_documents.docparse import DocparseError, Engine
from hif_documents.parse_worker import ParseWorker
from hif_documents.storage import MemoryObjectStore
from hif_documents.unpack_worker import INCOMPLETE, ArchiveUnpack
from tests.documents.test_parse_worker import FakeDocparse, store_blob
from tests.documents.test_unpack import CONFIG, JPEG, PDF, answer, entry, manifest, sha

ARCHIVE = b"PK\x03\x04 synthetic archive"
VERSION = Engine(engine={"docling": "2.0", "docparse_output": "4"}, config_sha256=CONFIG)


@pytest.fixture
def db(engine: SAEngine) -> Iterator[DatabaseService]:
    service = DatabaseService(engine=engine)
    yield service
    with service.transaction() as s:
        s.execute(delete(DocumentFile).where(col(DocumentFile.parent_file_id).is_not(None)))
        s.execute(delete(DocumentFile))
        s.execute(delete(Document))
        s.execute(delete(Expediente))
        s.execute(delete(Project).where(col(Project.key).like("seia:173%")))
        s.execute(delete(ParseRun))
        s.execute(delete(Blob))


class FakeUnpacker:
    """Answers from a script: docparse's ZIP bytes to write, or a DocparseError to raise."""

    def __init__(self, answers: Sequence[bytes | DocparseError]) -> None:
        self.answers = list(answers)
        self.calls = 0

    def unpack(self, data: BinaryIO, *, size: int, sha256: str, into: Path) -> None:
        assert (len(data.read()), sha256) == (size, sha(ARCHIVE))
        self.calls += 1
        got = self.answers.pop(0)
        if isinstance(got, DocparseError):
            raise got
        into.write_bytes(got)


@pytest.fixture
def store() -> MemoryObjectStore:
    return MemoryObjectStore()


def filed_archive(db: DatabaseService, store: MemoryObjectStore, *, copies: int = 1) -> tuple[int, list[int]]:
    """The archive blob, filed ``copies`` times in one synthetic expediente; its blob and file ids."""
    blob_id = store_blob(db, store, ARCHIVE, "application/zip")
    with db.transaction() as s:
        project = Project(key="seia:173", name="Synthetic")
        s.add(project)
        s.flush()
        expediente = Expediente(project_id=project.id, seia_id=173, name="Synthetic DIA")
        s.add(expediente)
        s.flush()
        files = []
        for n in range(copies):
            document = Document(expediente_id=expediente.id, source_ref=f"evaluacion/{n}")
            s.add(document)
            s.flush()
            f = DocumentFile(document_id=document.id, storage="object-store", path=f"173/{n}.zip", blob_id=blob_id)
            s.add(f)
            s.flush()
            files.append(f.id)
    return blob_id, files


def worker(db: DatabaseService, store: MemoryObjectStore, unpacker: FakeUnpacker, **kw: Any) -> ParseWorker:
    fake = FakeDocparse([], engine=kw.pop("version", VERSION))
    return ParseWorker(db, store, fake, lease=timedelta(minutes=5), unpack=ArchiveUnpack(db, store, unpacker))


def members(db: DatabaseService, parent_id: int) -> list[DocumentFile]:
    with db.read() as s:
        rows = s.scalars(
            select(DocumentFile).where(col(DocumentFile.parent_file_id) == parent_id).order_by(col(DocumentFile.id))
        )
        return list(rows)


def run_of(db: DatabaseService, blob_id: int) -> ParseRun:
    with db.read() as s:
        return s.scalars(select(ParseRun).where(col(ParseRun.blob_id) == blob_id).order_by(col(ParseRun.id))).all()[-1]


FOUR = manifest(
    [
        entry("anexos/plano.pdf", PDF),
        entry("anexos/plano.pdf", JPEG, media="image/jpeg"),  # the same path twice, other bytes
        entry("fotos.zip/foto.jpg", JPEG, media="image/jpeg"),  # a nested archive's entry
        entry("fotos.zip", None, skipped="archive: its entries follow"),
        entry("setup.exe", None, skipped="unsupported format"),
    ]
)


def test_an_archive_is_unpacked_into_member_files_under_every_copy(
    db: DatabaseService, store: MemoryObjectStore
) -> None:
    blob_id, [first, second] = filed_archive(db, store, copies=2)
    w = worker(db, store, FakeUnpacker([answer(FOUR, [PDF, JPEG])]))

    assert w.queue_current_engine() == 1  # the archive; nothing parseable yet
    [outcome] = w.run_until_empty()

    assert (outcome.status, outcome.members) == ("ok", 6)  # 3 members under each of the 2 copies
    run = run_of(db, blob_id)
    assert (run.status, run.manifest, run.engine["operation"]) == ("ok", FOUR, "unpack")
    for parent in (first, second):
        rows = members(db, parent)
        assert [(m.member_name, m.sha256, m.storage) for m in rows] == [
            ("anexos/plano.pdf", sha(PDF), "archive"),
            ("anexos/plano.pdf", sha(JPEG), "archive"),
            ("fotos.zip/foto.jpg", sha(JPEG), "archive"),
        ]
        assert {m.extracted_by_parse_run_id for m in rows} == {run.id}
        assert rows[2].original_name == "foto.jpg"
        assert all(m.path == f"file:{parent}!{m.member_key}" for m in rows)
    with db.read() as s:
        stored = dict(s.execute(select(col(Blob.sha256), col(Blob.content_type))).all())
    assert stored == {sha(ARCHIVE): "application/zip", sha(PDF): "application/pdf", sha(JPEG): "image/jpeg"}


def test_members_are_queued_for_parsing_after_the_unpack(db: DatabaseService, store: MemoryObjectStore) -> None:
    filed_archive(db, store)
    w = worker(db, store, FakeUnpacker([answer(FOUR, [PDF, JPEG])]))
    w.queue_current_engine()
    w.run_until_empty()
    assert w.queue_current_engine() == 2  # the PDF and the JPEG, each once


def test_unpacking_again_adds_nothing(db: DatabaseService, store: MemoryObjectStore) -> None:
    _, [parent] = filed_archive(db, store)
    w = worker(db, store, FakeUnpacker([answer(FOUR, [PDF, JPEG])]))
    w.queue_current_engine()
    w.run_until_empty()
    assert w.queue_current_engine() == 2  # only the members' parse runs: the unpack is done
    assert len(members(db, parent)) == 3


def test_an_incomplete_archive_is_a_partial_run(db: DatabaseService, store: MemoryObjectStore) -> None:
    blob_id, [parent] = filed_archive(db, store)
    damaged = manifest([entry("a.pdf", PDF), entry("b.zip", None, skipped="nested archive damaged")], complete=False)
    w = worker(db, store, FakeUnpacker([answer(damaged, [PDF])]))
    w.queue_current_engine()
    [outcome] = w.run_until_empty()
    run = run_of(db, blob_id)
    assert (outcome.status, run.status, run.errors) == ("partial", "partial", [INCOMPLETE])
    assert [m.member_name for m in members(db, parent)] == ["a.pdf"]


def test_a_new_engine_unpacks_again_and_retires_what_it_no_longer_lists(
    db: DatabaseService, store: MemoryObjectStore
) -> None:
    blob_id, [parent] = filed_archive(db, store)
    worker(db, store, FakeUnpacker([answer(FOUR, [PDF, JPEG])])).queue_current_engine()
    worker(db, store, FakeUnpacker([answer(FOUR, [PDF, JPEG])])).run_until_empty()
    first_run = run_of(db, blob_id).id

    newer = Engine(engine={"docling": "2.1", "docparse_output": "5"}, config_sha256=CONFIG)
    only_pdf = manifest([entry("anexos/plano.pdf", PDF)], output="5")
    w = worker(db, store, FakeUnpacker([answer(only_pdf, [PDF])]), version=newer)
    assert w.queue_current_engine() >= 1
    w.run_until_empty()
    second_run = run_of(db, blob_id).id

    rows = {(m.member_name, m.sha256): m for m in members(db, parent)}
    assert len(rows) == 3  # never deleted
    kept = rows["anexos/plano.pdf", sha(PDF)]
    assert (kept.extracted_by_parse_run_id, kept.retired_by_parse_run_id) == (second_run, None)
    gone = rows["fotos.zip/foto.jpg", sha(JPEG)]
    assert (gone.extracted_by_parse_run_id, gone.retired_by_parse_run_id) == (first_run, second_run)


@pytest.mark.parametrize(
    "case",
    [
        (DocparseError(413, "too_large"), "too_large", "too_large", 1),
        (DocparseError(415, "unsupported"), "unsupported", "unsupported", 1),
        (DocparseError(400, "encrypted"), "encrypted", "encrypted", 1),
        (DocparseError(503, "busy", retry_after_s=40), "queued", "released", 0),
        (DocparseError(504, "timeout"), "running", "retry", 1),
    ],
)
def test_docparse_errors_end_retry_or_release_the_unpack(
    db: DatabaseService, store: MemoryObjectStore, case: tuple[DocparseError, str, str, int]
) -> None:
    error, run_status, outcome, attempts = case
    blob_id, [parent] = filed_archive(db, store)
    w = worker(db, store, FakeUnpacker([error]))
    w.queue_current_engine()
    [got] = w.run_until_empty()
    run = run_of(db, blob_id)
    assert (got.status, run.status, run.attempts) == (outcome, run_status, attempts)
    assert members(db, parent) == []


def test_an_answer_from_another_engine_fails_the_run(db: DatabaseService, store: MemoryObjectStore) -> None:
    blob_id, [parent] = filed_archive(db, store)
    w = worker(db, store, FakeUnpacker([answer(manifest([entry("a.pdf", PDF)], output="9"), [PDF])]))
    w.queue_current_engine()
    [got] = w.run_until_empty()
    assert (got.status, run_of(db, blob_id).error) == ("failed", "engine_changed")
    assert members(db, parent) == []


def test_a_broken_answer_is_retried_and_nothing_is_stored(db: DatabaseService, store: MemoryObjectStore) -> None:
    blob_id, [parent] = filed_archive(db, store)
    w = worker(db, store, FakeUnpacker([b"not a zip"]))
    w.queue_current_engine()
    [got] = w.run_until_empty()
    assert (got.status, run_of(db, blob_id).attempts) == ("retry", 1)
    assert members(db, parent) == []


def test_a_worker_that_does_not_unpack_gives_an_archive_run_back(db: DatabaseService, store: MemoryObjectStore) -> None:
    blob_id, _ = filed_archive(db, store)
    worker(db, store, FakeUnpacker([])).queue_current_engine()
    plain = ParseWorker(db, store, FakeDocparse([], engine=VERSION), lease=timedelta(minutes=5))
    [got] = plain.run_until_empty()
    run = run_of(db, blob_id)
    assert (got.status, run.status, run.attempts) == ("released", "queued", 0)


def test_a_member_lease_lost_to_another_worker_writes_nothing(db: DatabaseService, store: MemoryObjectStore) -> None:
    blob_id, [parent] = filed_archive(db, store)
    w = worker(db, store, FakeUnpacker([answer(FOUR, [PDF, JPEG])]))
    w.queue_current_engine()

    class Stealing(FakeUnpacker):
        def unpack(self, data: BinaryIO, *, size: int, sha256: str, into: Path) -> None:
            super().unpack(data, size=size, sha256=sha256, into=into)
            with db.transaction() as s:  # another worker re-claimed the run meanwhile
                s.execute(update(ParseRun).where(col(ParseRun.blob_id) == blob_id).values(attempts=2))

    stolen = ParseWorker(
        db,
        store,
        FakeDocparse([], engine=VERSION),
        lease=timedelta(minutes=5),
        unpack=ArchiveUnpack(db, store, Stealing([answer(FOUR, [PDF, JPEG])])),
    )
    [got] = stolen.run_until_empty()
    assert got.status == "fenced"
    assert members(db, parent) == []
    assert run_of(db, blob_id).manifest is None


def file_again(db: DatabaseService, blob_id: int) -> int:
    """Another copy of the archive, filed in the same expediente after its unpack: its file id."""
    with db.transaction() as s:
        expediente = s.scalars(select(Expediente).where(col(Expediente.seia_id) == 173)).one()
        document = Document(expediente_id=expediente.id, source_ref="evaluacion/late")
        s.add(document)
        s.flush()
        f = DocumentFile(document_id=document.id, storage="object-store", path="173/late.zip", blob_id=blob_id)
        s.add(f)
        s.flush()
        return f.id


NEWER = Engine(engine={"docling": "2.1", "docparse_output": "5"}, config_sha256=CONFIG)


def unpack_with(db: DatabaseService, store: MemoryObjectStore, version: Engine, zipped: bytes) -> None:
    w = worker(db, store, FakeUnpacker([zipped]), version=version)
    w.queue_current_engine()
    w.run_until_empty()


def test_an_incomplete_re_extraction_retires_nothing(db: DatabaseService, store: MemoryObjectStore) -> None:
    _, [parent] = filed_archive(db, store)
    unpack_with(db, store, VERSION, answer(FOUR, [PDF, JPEG]))
    damaged = manifest([entry("anexos/plano.pdf", PDF)], complete=False, output="5")
    unpack_with(db, store, NEWER, answer(damaged, [PDF]))
    assert [m.retired_by_parse_run_id for m in members(db, parent)] == [None, None, None]


def test_a_member_listed_again_is_no_longer_retired(db: DatabaseService, store: MemoryObjectStore) -> None:
    blob_id, [parent] = filed_archive(db, store)
    unpack_with(db, store, VERSION, answer(FOUR, [PDF, JPEG]))
    unpack_with(db, store, NEWER, answer(manifest([entry("anexos/plano.pdf", PDF)], output="5"), [PDF]))
    third = Engine(engine={"docling": "2.2", "docparse_output": "6"}, config_sha256=CONFIG)
    unpack_with(db, store, third, answer({**FOUR, "docparse_output": "6"}, [PDF, JPEG]))
    rows = members(db, parent)
    assert {m.retired_by_parse_run_id for m in rows} == {None}
    assert {m.extracted_by_parse_run_id for m in rows} == {run_of(db, blob_id).id}


def test_a_copy_filed_after_the_unpack_gets_its_members(db: DatabaseService, store: MemoryObjectStore) -> None:
    blob_id, [first] = filed_archive(db, store)
    unpack_with(db, store, VERSION, answer(FOUR, [PDF, JPEG]))
    late = file_again(db, blob_id)
    assert members(db, late) == []

    w = worker(db, store, FakeUnpacker([]))  # no new unpack: the stored manifest is enough
    w.queue_current_engine()

    want = [(m.member_name, m.member_key, m.extracted_by_parse_run_id) for m in members(db, first)]
    assert [(m.member_name, m.member_key, m.extracted_by_parse_run_id) for m in members(db, late)] == want
