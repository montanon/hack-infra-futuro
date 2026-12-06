"""HIF-104: parse runs, pages and chunks. Every CHECK and key rejects a bad row on real Postgres, the generated
``tsv`` stems Spanish, Q9 finds a chunk once per blob, and the work queue is fenced. Synthetic data only."""

from datetime import timedelta
from decimal import Decimal
from typing import Any

import pytest
from sqlalchemy import delete, func, insert, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from sqlmodel import SQLModel, col

from hif_db.models import Blob, Document, DocumentFile, Expediente, ParsedPage, ParseRun, Project, TextChunk
from hif_db.repositories import ChunkRow, PageRow, ParseRunRepository, TextSearch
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
