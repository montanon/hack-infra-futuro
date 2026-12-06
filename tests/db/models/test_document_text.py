"""HIF-104: parse runs, pages and chunks. Every CHECK and key rejects a bad row on real Postgres, the generated
``tsv`` stems Spanish, Q9 finds a chunk once per blob, and the work queue is fenced. Synthetic data only."""

from collections.abc import Iterator
from datetime import timedelta
from decimal import Decimal
from typing import Any

import pytest
from sqlalchemy import Table, delete, func, insert, select, update
from sqlalchemy.engine import Engine
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from sqlmodel import SQLModel, col

from hif_db.models import Blob, Document, DocumentFile, Expediente, ParsedPage, ParseRun, Project, TextChunk
from hif_db.repositories import ChunkRow, PageRow, ParseRunRepository, TextSearch
from hif_db.service import DatabaseService
from tests.db.models.test_blob import make_blob, rejects

PAGES = SQLModel.metadata.tables["parsed_page"]
CHUNKS = SQLModel.metadata.tables["text_chunk"]
ENGINE_JSON = {"docling": "2.0", "tesseract": "5.5.2"}
E1, E2, E3 = "1" * 64, "2" * 64, "3" * 64
C1 = "c" * 64
LEASE = timedelta(minutes=10)


def run(blob_id: int, engine_sha: str = E1, **overrides: Any) -> ParseRun:
    r = ParseRun(blob_id=blob_id, engine=ENGINE_JSON, engine_sha256=engine_sha, config_sha256=C1, schema_version=1)
    for name, value in overrides.items():
        setattr(r, name, value)
    return r


def stored_blob(session: Session, seed: str = "a") -> Blob:
    b = make_blob(seed)
    session.add(b)
    session.flush()
    return b


def stored_run(session: Session, blob: Blob, engine_sha: str = E1, **overrides: Any) -> ParseRun:
    r = run(blob.id, engine_sha, **overrides)
    session.add(r)
    session.flush()
    return r


def chunk(run_id: int, no: int, text: str, **overrides: Any) -> TextChunk:
    c = TextChunk(parse_run_id=run_id, chunk_no=no, page_from=1, page_to=1, text=text, char_count=len(text))
    for name, value in overrides.items():
        setattr(c, name, value)
    return c


def page(run_id: int, no: int = 1, **overrides: Any) -> ParsedPage:
    p = ParsedPage(parse_run_id=run_id, page_no=no, method="text", text="t", markdown="# t", char_count=1)
    for name, value in overrides.items():
        setattr(p, name, value)
    return p


def pages(n: int) -> list[PageRow]:
    return [PageRow(page_no=i, method="text", text=f"texto {i}", markdown=f"# texto {i}") for i in range(1, n + 1)]


def chunks(n: int, text: str = "evaluación ambiental") -> list[ChunkRow]:
    return [ChunkRow(i, 1, 1, ["1. Intro"], f"{text} {i}", False) for i in range(n)]


def finish(repo: ParseRunRepository, run_id: int, attempts: int, status: str = "ok", **kw: Any) -> bool:
    args: dict[str, Any] = {
        "pages": pages(2),
        "chunks": chunks(2),
        "paginated": True,
        "truncated": False,
        "page_count": 2,
        "duration_ms": 10,
    }
    return repo.finish(run_id, attempts, status=status, **{**args, **kw})


# ── columns, CHECKs and keys ────────────────────────────────────────────────────


def test_every_status_of_the_vocabulary_is_accepted(session: Session) -> None:
    statuses = ("queued", "running", "ok", "partial", "failed", "unsupported", "too_large", "encrypted")
    for i, status in enumerate(statuses):
        stored_run(session, stored_blob(session, f"s{i}"), status=status)


def test_a_queued_run_has_defaults(session: Session) -> None:
    r = stored_run(session, stored_blob(session))
    session.refresh(r)
    assert (r.status, r.attempts, r.is_current, r.errors) == ("queued", 0, False, [])
    assert r.engine == ENGINE_JSON
    assert r.paginated is None
    assert r.truncated is None


def test_each_parse_run_check_rejects_a_bad_row(session: Session) -> None:
    b = stored_blob(session)
    rejects(session, run(b.id, "XYZ" + "0" * 61))
    rejects(session, run(b.id, config_sha256="A" * 64))
    rejects(session, run(b.id, schema_version=0))
    rejects(session, run(b.id, attempts=4))
    rejects(session, run(b.id, attempts=-1))
    rejects(session, run(b.id, status="unknown"))
    rejects(session, run(b.id, status="queued", is_current=True))
    rejects(session, run(b.id, status="failed", is_current=True))
    rejects(session, run(999_999))  # no such blob


def test_parse_run_key_is_blob_engine_and_config(session: Session) -> None:
    b = stored_blob(session)
    stored_run(session, b)
    rejects(session, run(b.id))
    stored_run(session, b, E2)  # another engine
    other = run(b.id, config_sha256="d" * 64)  # another config
    session.add(other)
    session.flush()


def test_a_blob_has_one_current_run(session: Session) -> None:
    b = stored_blob(session)
    stored_run(session, b, status="ok", is_current=True)
    rejects(session, run(b.id, E2, status="ok", is_current=True))
    stored_run(session, b, E2, status="ok")
    stored_run(session, stored_blob(session, "b"), status="ok", is_current=True)  # another blob


def test_blob_with_runs_cannot_be_deleted(session: Session) -> None:
    b = stored_blob(session)
    stored_run(session, b)
    savepoint = session.begin_nested()
    session.delete(b)
    with pytest.raises(IntegrityError):
        session.flush()
    savepoint.rollback()


def test_parsed_page_checks_and_defaults(session: Session) -> None:
    r = stored_run(session, stored_blob(session))
    rejects(session, page(r.id, 0))
    rejects(session, page(r.id, method="figure"))
    rejects(session, page(r.id, char_count=-1))
    rejects(session, page(r.id, markdown=None))
    rejects(session, page(r.id, method="ocr", ocr_confidence=Decimal("1.001")))
    rejects(session, page(r.id, method="ocr", ocr_confidence=Decimal("-0.1")))
    rejects(session, page(r.id, method="text", ocr_confidence=Decimal("0.5")))  # confidence only for OCR pages
    session.add(page(r.id, 2, method="ocr", ocr_confidence=Decimal("0.874")))
    session.add(page(r.id, 3, method="ocr"))  # an OCR page may have no confidence
    session.flush()
    session.add(ParsedPage(parse_run_id=r.id, page_no=1, text="t", markdown="m", char_count=1))
    session.flush()
    stored = session.get(ParsedPage, (r.id, 1))
    assert stored is not None
    assert stored.method == "text"
    savepoint = session.begin_nested()  # primary key
    with pytest.raises(IntegrityError):
        session.execute(insert(PAGES).values(parse_run_id=r.id, page_no=1, text="t", markdown="m", char_count=1))
    savepoint.rollback()


def test_text_chunk_checks_and_keys(session: Session) -> None:
    r = stored_run(session, stored_blob(session))
    rejects(session, chunk(r.id, -1, "x"))
    rejects(session, chunk(r.id, 0, "x", page_from=0))
    rejects(session, chunk(r.id, 0, "x", page_from=3, page_to=2))
    rejects(session, chunk(r.id, 0, "x", char_count=-1))
    c = chunk(r.id, 0, "x", page_from=2, page_to=5)
    session.add(c)
    session.flush()
    session.refresh(c)
    assert c.heading_path == []
    assert c.has_ocr is False
    rejects(session, chunk(r.id, 0, "other"))  # (parse_run_id, chunk_no)


def test_pages_and_chunks_cascade_with_their_run(session: Session) -> None:
    r = stored_run(session, stored_blob(session))
    session.add_all([page(r.id), chunk(r.id, 0, "x")])
    session.flush()
    session.execute(delete(ParseRun).where(col(ParseRun.id) == r.id))
    assert session.scalar(select(func.count()).select_from(ParsedPage)) == 0
    assert session.scalar(select(func.count()).select_from(TextChunk)) == 0


# ── the generated column and full-text search ───────────────────────────────────


def test_tsv_is_a_stored_generated_column_with_the_spanish_config(session: Session) -> None:
    row = (
        session.connection()
        .exec_driver_sql(
            "SELECT generation_expression, is_generated FROM information_schema.columns "
            "WHERE table_name = 'text_chunk' AND column_name = 'tsv'"
        )
        .one()
    )
    assert "to_tsvector('spanish'::regconfig, text)" in row[0]
    assert row[1] == "ALWAYS"


def current_run_with(session: Session, texts: list[str], seed: str = "a") -> tuple[Blob, ParseRun]:
    b = stored_blob(session, seed)
    r = stored_run(session, b, status="ok", is_current=True)
    session.add_all(chunk(r.id, i, t) for i, t in enumerate(texts))
    session.flush()
    return b, r


def test_a_spanish_stemmed_query_matches(session: Session) -> None:
    b, _ = current_run_with(session, ["Se exige la evaluación de impacto", "Otro asunto distinto"])
    hits = TextSearch(session).in_blob(b.id, "evaluaciones", 10)
    assert [h.chunk_no for h in hits] == [0]
    assert TextSearch(session).in_blob(b.id, "inexistente", 10) == []


def test_search_ignores_runs_that_are_not_current(session: Session) -> None:
    b = stored_blob(session)
    old = stored_run(session, b, status="ok")
    session.add(chunk(old.id, 0, "evaluación"))
    session.flush()
    assert TextSearch(session).in_blob(b.id, "evaluación", 10) == []


def test_the_search_uses_the_gin_index(session: Session) -> None:
    words = ["agua", "suelo", "aire", "ruido", "flora", "fauna", "paisaje", "clima"]
    b, _ = current_run_with(session, [f"{words[i % 8]} {i} {words[(i * 3) % 8]} texto largo" for i in range(400)])
    session.connection().exec_driver_sql("ANALYZE text_chunk")
    # The index must be usable for this predicate; forbidding seq scans keeps the test off cost estimates.
    session.connection().exec_driver_sql("SET LOCAL enable_seqscan = off")
    stmt = TextSearch.blob_statement(b.id, "evaluación", 5)
    sql = str(stmt.compile(dialect=session.get_bind().dialect, compile_kwargs={"literal_binds": True}))
    plan = "\n".join(row[0] for row in session.connection().exec_driver_sql("EXPLAIN " + sql))
    assert "ix_text_chunk_tsv" in plan, plan


@pytest.fixture
def expediente(session: Session) -> Expediente:
    project = Project(key="seia:1", name="Synthetic")
    session.add(project)
    session.flush()
    e = Expediente(project_id=project.id, seia_id=1, name="Synthetic DIA")
    session.add(e)
    session.flush()
    return e


def file_of(session: Session, e: Expediente, ref: str, blob: Blob) -> DocumentFile:
    d = Document(expediente_id=e.id, source_ref=ref)
    session.add(d)
    session.flush()
    f = DocumentFile(document_id=d.id, storage="object-store", path=f"{e.id}/{ref}", blob_id=blob.id)
    session.add(f)
    session.flush()
    return f


def test_q9_gives_one_row_per_chunk_listing_every_file_that_shares_the_blob(
    session: Session, expediente: Expediente
) -> None:
    blob, r = current_run_with(session, ["la evaluación ambiental", "sin relación"])
    f1 = file_of(session, expediente, "evaluacion/1", blob)
    f2 = file_of(session, expediente, "evaluacion/2", blob)  # the same bytes filed twice
    outside = Project(key="seia:2", name="Other")
    session.add(outside)
    session.flush()
    other = Expediente(project_id=outside.id, seia_id=2, name="Other DIA")
    session.add(other)
    session.flush()
    file_of(session, other, "evaluacion/9", blob)  # another expediente: not listed

    rows = TextSearch(session).in_expediente(expediente.id, "evaluaciones", 10)
    assert len(rows) == 1
    row = rows[0]
    assert (row.parse_run_id, row.chunk_no, row.page_from, row.page_to) == (r.id, 0, 1, 1)
    assert row.file_ids == sorted([f1.id, f2.id])
    assert row.rank > 0
    assert TextSearch(session).in_expediente(other.id + 1, "evaluación", 10) == []


def test_q9_limit_returns_that_many_distinct_chunks(session: Session, expediente: Expediente) -> None:
    blob, _ = current_run_with(session, [f"evaluación número {i}" for i in range(6)])
    file_of(session, expediente, "a", blob)
    file_of(session, expediente, "b", blob)
    rows = TextSearch(session).in_expediente(expediente.id, "evaluación", 4)
    assert len(rows) == 4
    assert len({(r.parse_run_id, r.chunk_no) for r in rows}) == 4
    assert all(len(r.file_ids) == 2 for r in rows)


def test_q10_current_pages_in_order(session: Session) -> None:
    b = stored_blob(session)
    old = stored_run(session, b, E1, status="ok")
    new = stored_run(session, b, E2, status="ok", is_current=True)
    session.add_all([page(old.id, 1), page(new.id, 2), page(new.id, 1)])
    session.flush()
    got = TextSearch(session).current_pages(b.id)
    assert [(p.parse_run_id, p.page_no) for p in got] == [(new.id, 1), (new.id, 2)]


# ── the queue and the fenced worker (committed transactions) ────────────────────


@pytest.fixture
def db(engine: Engine) -> Iterator[DatabaseService]:
    service = DatabaseService(engine=engine)
    try:
        yield service
    finally:
        with service.transaction() as s:
            s.execute(delete(ParseRun))  # pages and chunks cascade
            s.execute(delete(Blob))
        service.dispose()


def queued(db: DatabaseService, *seeds: str) -> list[int]:
    """Committed blobs, each with a queued run; the run ids in blob order."""
    with db.transaction() as s:
        blobs = [stored_blob(s, seed) for seed in seeds]
        return [stored_run(s, b).id for b in blobs]


def expire_lease(db: DatabaseService, run_id: int) -> None:
    with db.transaction() as s:
        s.execute(
            update(ParseRun)
            .where(col(ParseRun.id) == run_id)
            .values(lease_expires_at=func.now() - timedelta(seconds=5))
        )


def row(db: DatabaseService, run_id: int) -> ParseRun:
    with db.read() as s:
        found = s.get(ParseRun, run_id)
        assert found is not None
        return found


def count(db: DatabaseService, table: Table, run_id: int) -> int:
    with db.read() as s:
        return s.scalar(select(func.count()).select_from(table).where(table.c.parse_run_id == run_id)) or 0


def test_queue_inserts_only_missing_runs(db: DatabaseService) -> None:
    with db.transaction() as s:
        ids = [stored_blob(s, seed).id for seed in "abc"]
    kw: dict[str, Any] = {"engine": ENGINE_JSON, "engine_sha256": E1, "config_sha256": C1, "schema_version": 1}
    with db.transaction() as s:
        assert ParseRunRepository(s).queue([ids[0], ids[1], ids[1]], **kw) == 2
    with db.transaction() as s:
        assert ParseRunRepository(s).queue(ids, **kw) == 1
        assert ParseRunRepository(s).queue(ids, **kw) == 0
        assert ParseRunRepository(s).queue([], **kw) == 0
        other = {**kw, "engine_sha256": E2}
        assert ParseRunRepository(s).queue(ids[:1], **other) == 1  # a new engine queues a new run


def test_claim_renew_finish(db: DatabaseService) -> None:
    (run_id,) = queued(db, "a")
    with db.transaction() as s:
        assert ParseRunRepository(s).claim_next(LEASE) == (run_id, 1)
    claimed = row(db, run_id)
    assert claimed.status == "running"
    assert claimed.started_at is not None
    assert claimed.lease_expires_at is not None
    with db.transaction() as s:
        assert ParseRunRepository(s).claim_next(LEASE) is None  # nothing else, and a live lease is not taken
        assert ParseRunRepository(s).renew(run_id, 1, LEASE)
    with db.transaction() as s:
        assert finish(ParseRunRepository(s), run_id, 1, errors=["table-detector"], status="partial")
    done = row(db, run_id)
    assert (done.status, done.is_current, done.finished_at is not None, done.lease_expires_at) == (
        "partial",
        True,
        True,
        None,
    )
    assert (done.paginated, done.truncated, done.page_count, done.duration_ms) == (True, False, 2, 10)
    assert done.errors == ["table-detector"]
    assert done.char_count == len("texto 1") + len("texto 2")
    assert count(db, PAGES, run_id) == 2
    assert count(db, CHUNKS, run_id) == 2


def test_an_expired_lease_is_taken_and_the_first_worker_is_fenced_out(db: DatabaseService) -> None:
    (run_id,) = queued(db, "a")
    with db.transaction() as s:
        assert ParseRunRepository(s).claim_next(LEASE) == (run_id, 1)
    expire_lease(db, run_id)
    with db.transaction() as s:
        assert ParseRunRepository(s).claim_next(LEASE) == (run_id, 2)
    with db.transaction() as s:  # the first worker comes back
        repo = ParseRunRepository(s)
        assert not repo.renew(run_id, 1, LEASE)
        assert not repo.release(run_id, 1)
        assert not finish(repo, run_id, 1)
        assert not repo.fail(run_id, 1, status="failed", error="X", duration_ms=1)
    assert (count(db, PAGES, run_id), count(db, CHUNKS, run_id)) == (0, 0)
    assert row(db, run_id).status == "running"
    with db.transaction() as s:
        assert finish(ParseRunRepository(s), run_id, 2)
    assert count(db, PAGES, run_id) == 2
    assert row(db, run_id).attempts == 2


def test_a_run_that_expires_at_three_attempts_fails(db: DatabaseService) -> None:
    (run_id,) = queued(db, "a")
    for attempt in (1, 2, 3):
        with db.transaction() as s:
            assert ParseRunRepository(s).claim_next(LEASE) == (run_id, attempt)
        expire_lease(db, run_id)
    with db.transaction() as s:
        assert ParseRunRepository(s).claim_next(LEASE) is None
    failed = row(db, run_id)
    assert (failed.status, failed.attempts, failed.is_current) == ("failed", 3, False)
    assert failed.finished_at is not None


def test_release_is_fenced_and_does_not_spend_an_attempt(db: DatabaseService) -> None:
    (run_id,) = queued(db, "a")
    with db.transaction() as s:
        assert ParseRunRepository(s).claim_next(LEASE) == (run_id, 1)
    with db.transaction() as s:
        assert not ParseRunRepository(s).release(run_id, 2)  # not the holder's token
    assert row(db, run_id).status == "running"
    with db.transaction() as s:
        assert ParseRunRepository(s).release(run_id, 1)
    released = row(db, run_id)
    assert (released.status, released.attempts, released.lease_expires_at) == ("queued", 0, None)
    with db.transaction() as s:
        assert not ParseRunRepository(s).release(run_id, 1)  # no longer running
        assert not finish(ParseRunRepository(s), run_id, 1)
        assert ParseRunRepository(s).claim_next(LEASE) == (run_id, 1)  # claimed again with the same token


def test_claims_hand_out_the_oldest_run_first_and_skip_locked_rows(db: DatabaseService, engine: Engine) -> None:
    first, second = queued(db, "a", "b")
    other = DatabaseService(engine=engine)
    with db.transaction() as s1:
        assert ParseRunRepository(s1).claim_next(LEASE) == (first, 1)
        with other.transaction() as s2:  # the first row is locked by the open transaction above
            assert ParseRunRepository(s2).claim_next(LEASE) == (second, 1)


def test_a_finished_run_is_immutable(db: DatabaseService) -> None:
    (run_id,) = queued(db, "a")
    with db.transaction() as s:
        ParseRunRepository(s).claim_next(LEASE)
    with db.transaction() as s:
        assert finish(ParseRunRepository(s), run_id, 1)
    with db.transaction() as s:
        repo = ParseRunRepository(s)
        assert not finish(repo, run_id, 1, pages=pages(5), chunks=chunks(5))
        assert not repo.renew(run_id, 1, LEASE)
        assert not repo.release(run_id, 1)
        assert not repo.fail(run_id, 1, status="failed", error="X", duration_ms=1)
        assert repo.claim_next(LEASE) is None
    assert count(db, PAGES, run_id) == 2
    assert row(db, run_id).status == "ok"


@pytest.mark.parametrize("status", ["failed", "unsupported", "too_large"])
def test_a_run_without_text_ends_with_its_status(db: DatabaseService, status: str) -> None:
    (run_id,) = queued(db, "a")
    with db.transaction() as s:
        ParseRunRepository(s).claim_next(LEASE)
    with db.transaction() as s:
        assert ParseRunRepository(s).fail(run_id, 1, status=status, error="Timeout:124", duration_ms=5)
    ended = row(db, run_id)
    assert (ended.status, ended.error, ended.duration_ms, ended.is_current) == (status, "Timeout:124", 5, False)


def test_finish_and_fail_refuse_the_wrong_statuses(session: Session) -> None:
    repo = ParseRunRepository(session)
    with pytest.raises(ValueError, match="use fail"):
        finish(repo, 1, 1, status="failed")
    with pytest.raises(ValueError, match="fail takes"):
        repo.fail(1, 1, status="ok", error="x", duration_ms=1)


def test_a_truncated_run_keeps_the_files_page_count(db: DatabaseService) -> None:
    (run_id,) = queued(db, "a")
    with db.transaction() as s:
        ParseRunRepository(s).claim_next(LEASE)
    with db.transaction() as s:
        assert finish(ParseRunRepository(s), run_id, 1, pages=pages(3), truncated=True, page_count=500)
    done = row(db, run_id)
    assert done.truncated is True
    assert done.page_count == 500
    assert count(db, PAGES, run_id) == 3


# ── who is current ──────────────────────────────────────────────────────────────


def run_to_end(db: DatabaseService, run_id: int, status: str) -> None:
    with db.transaction() as s:
        claimed = ParseRunRepository(s).claim_next(LEASE)
        assert claimed is not None
        assert claimed[0] == run_id
        assert finish(ParseRunRepository(s), run_id, claimed[1], status=status)


def current_ids(db: DatabaseService, blob_id: int) -> list[int]:
    with db.read() as s:
        return list(
            s.scalars(select(col(ParseRun.id)).where(col(ParseRun.blob_id) == blob_id, col(ParseRun.is_current)))
        )


def test_the_newest_ok_run_becomes_current(db: DatabaseService) -> None:
    with db.transaction() as s:
        b = stored_blob(s)
        first = stored_run(s, b, E1).id
        second = stored_run(s, b, E2).id
    run_to_end(db, first, "ok")
    assert current_ids(db, b.id) == [first]
    run_to_end(db, second, "ok")
    assert current_ids(db, b.id) == [second]
    assert row(db, first).status == "ok"  # the older run keeps its text
    assert count(db, CHUNKS, first) == 2


def test_a_partial_run_is_current_only_without_an_ok_run(db: DatabaseService) -> None:
    with db.transaction() as s:
        b = stored_blob(s)
        partial_1, partial_2, ok, partial_3 = (stored_run(s, b, sha).id for sha in (E1, E2, E3, "4" * 64))
    run_to_end(db, partial_1, "partial")
    assert current_ids(db, b.id) == [partial_1]
    run_to_end(db, partial_2, "partial")  # the newer partial replaces the older one
    assert current_ids(db, b.id) == [partial_2]
    run_to_end(db, ok, "ok")
    assert current_ids(db, b.id) == [ok]
    run_to_end(db, partial_3, "partial")  # an ok run exists: the partial one is not current
    assert current_ids(db, b.id) == [ok]
