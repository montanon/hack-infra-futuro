"""HIF-104: the parse worker sends stored blobs to docparse (a fake here) and stores pages and chunks.

Real Postgres, in-memory object store, synthetic text: no personal data, no docparse container.
"""

import hashlib
import io
from collections.abc import Iterator, Sequence
from contextlib import AbstractContextManager
from datetime import timedelta
from decimal import Decimal
from typing import Any, BinaryIO

import pytest
from sqlalchemy import delete, func, select, update
from sqlalchemy.engine import Engine as SAEngine
from sqlmodel import col

from hif_db.models import Blob, ParsedPage, ParseRun, TextChunk
from hif_db.repositories import BlobRepository, TextSearch
from hif_db.service import DatabaseService
from hif_documents.docparse import DocparseError, Engine, ParseResult
from hif_documents.pages import TextPage
from hif_documents.parse_worker import ParseWorker
from hif_documents.storage import MemoryObjectStore, ObjectNotFoundError, blob_key

ENGINE = Engine(engine={"docling": "2.0", "tesseract": "5.5.2"}, config_sha256="c" * 64)


@pytest.fixture
def db(engine: SAEngine) -> Iterator[DatabaseService]:
    service = DatabaseService(engine=engine)
    yield service
    with service.transaction() as s:
        s.execute(delete(ParseRun))
        s.execute(delete(Blob))


class FakeDocparse:
    """Answers from a script: one entry per call, a ParseResult or a DocparseError to raise."""

    def __init__(self, answers: Sequence[ParseResult | DocparseError], engine: Engine = ENGINE) -> None:
        self.answers = list(answers)
        self.engine = engine
        self.calls: list[dict[str, Any]] = []

    def ready(self) -> bool:
        return True

    def version(self) -> Engine:
        return self.engine

    def parse(
        self, data: BinaryIO, *, size: int, sha256: str, first_page: int = 1, max_pages: int = 500
    ) -> ParseResult:
        body = data.read()
        assert (len(body), hashlib.sha256(body).hexdigest()) == (size, sha256)  # the stored bytes, whole
        self.calls.append({"first_page": first_page, "max_pages": max_pages})
        answer = self.answers.pop(0)
        if isinstance(answer, DocparseError):
            raise answer
        return answer


def result(
    pages: Sequence[TextPage],
    *,
    page_count: int | None = None,
    truncated: bool = False,
    status: str = "ok",
    engine: Engine = ENGINE,
) -> ParseResult:
    return ParseResult(
        schema_version=1,
        engine=engine,
        status="ok" if status == "ok" else "partial",
        paginated=True,
        page_count=page_count or len(pages),
        truncated=truncated,
        pages=list(pages),
        errors=[] if status == "ok" else ["ocr"],
        duration_ms=10,
    )


def store_blob(db: DatabaseService, store: MemoryObjectStore, content: bytes, content_type: str) -> int:
    digest = hashlib.sha256(content).hexdigest()
    stored = store.put(
        blob_key(digest), io.BytesIO(content), size=len(content), sha256=digest, content_type=content_type
    )
    with db.transaction() as s:
        BlobRepository(s).upsert_many(
            [Blob(sha256=digest, key=stored.key, bytes=len(content), content_type=content_type, etag=stored.etag)]
        )
        blob = BlobRepository(s).by_sha256(digest)
        assert blob is not None
        return blob.id


def worker(db: DatabaseService, store: MemoryObjectStore, fake: FakeDocparse, window: int = 500) -> ParseWorker:
    return ParseWorker(db, store, fake, lease=timedelta(minutes=5), window=window)


def run_of(db: DatabaseService, blob_id: int) -> ParseRun:
    with db.read() as s:
        return s.scalars(select(ParseRun).where(col(ParseRun.blob_id) == blob_id)).one()


def test_a_pdf_is_parsed_chunked_and_searchable(db: DatabaseService) -> None:
    store = MemoryObjectStore()
    pdf = store_blob(db, store, b"%PDF-1.7 synthetic", "application/pdf")
    store_blob(db, store, b"<Documento/>", "application/xml")  # docparse does not read XML acts: never queued
    fake = FakeDocparse(
        [
            result(
                [
                    TextPage(1, "3 DESCRIPCIÓN DEL PROYECTO\n\nEl proyecto contempla evaluaciones de ruido.", "# 3"),
                    TextPage(2, "Tabla escaneada", ocr=True, ocr_confidence=0.9612),
                ]
            )
        ]
    )
    w = worker(db, store, fake)
    assert w.queue_current_engine() == 1
    assert w.queue_current_engine() == 0  # same engine and config: nothing new
    [outcome] = w.run_until_empty()
    assert (outcome.status, outcome.pages) == ("ok", 2)

    r = run_of(db, pdf)
    assert (r.status, r.is_current, r.page_count, r.engine_sha256) == ("ok", True, 2, ENGINE.engine_sha256)
    with db.read() as s:
        pages = s.scalars(select(ParsedPage).order_by(col(ParsedPage.page_no))).all()
        assert [(p.method, p.ocr_confidence) for p in pages] == [("text", None), ("ocr", Decimal("0.961"))]
        hits = TextSearch(s).in_blob(pdf, "evaluación", 5)
        assert len(hits) == 1
        assert list(hits[0].heading_path) == ["3 DESCRIPCIÓN DEL PROYECTO"]


def test_a_long_file_is_read_window_by_window_into_one_run(db: DatabaseService) -> None:
    store = MemoryObjectStore()
    blob = store_blob(db, store, b"%PDF big", "application/pdf")
    fake = FakeDocparse(
        [
            result([TextPage(1, "uno"), TextPage(2, "dos")], page_count=5, truncated=True),
            result([TextPage(3, "tres"), TextPage(4, "cuatro")], page_count=5, truncated=True),
            result([TextPage(5, "cinco")], page_count=5),
        ]
    )
    w = worker(db, store, fake, window=2)
    w.queue_current_engine()
    w.run_until_empty()
    assert [c["first_page"] for c in fake.calls] == [1, 3, 5]
    r = run_of(db, blob)
    assert (r.status, r.page_count, r.truncated) == ("ok", 5, False)
    with db.read() as s:
        assert s.scalars(select(col(ParsedPage.page_no)).order_by(col(ParsedPage.page_no))).all() == [1, 2, 3, 4, 5]


@pytest.mark.parametrize(
    ("http_status", "error", "status"),
    [
        (415, "unsupported_format", "unsupported"),
        (413, "too_large", "too_large"),
        (400, "encrypted", "encrypted"),
        (400, "unparseable", "failed"),
        (507, "memory", "failed"),
    ],
)
def test_a_final_refusal_ends_the_run_with_its_status(
    db: DatabaseService, http_status: int, error: str, status: str
) -> None:
    store = MemoryObjectStore()
    blob = store_blob(db, store, b"%PDF x", "application/pdf")
    w = worker(db, store, FakeDocparse([DocparseError(http_status, error)]))
    w.queue_current_engine()
    [outcome] = w.run_until_empty()
    r = run_of(db, blob)
    assert (outcome.status, r.status, r.error, r.is_current, r.attempts) == (status, status, error, False, 1)
    with db.read() as s:
        assert s.scalars(select(TextChunk)).all() == []


def _expire(db: DatabaseService) -> None:
    """Retries wait out a backoff lease; end every lease now, as if the backoff had passed."""
    with db.transaction() as s:
        s.execute(
            update(ParseRun)
            .where(col(ParseRun.status) == "running")
            .values(lease_expires_at=func.now() - timedelta(seconds=1))
        )


def test_a_retryable_error_spends_an_attempt_and_the_third_is_final(db: DatabaseService) -> None:
    store = MemoryObjectStore()
    blob = store_blob(db, store, b"%PDF y", "application/pdf")
    fake = FakeDocparse([DocparseError(502, "engine_died")] * 3)
    w = worker(db, store, fake)
    w.queue_current_engine()
    statuses = []
    for _ in range(3):
        statuses.append(w.run_next())
        _expire(db)
    assert [o.status for o in statuses if o] == ["retry", "retry", "failed"]
    r = run_of(db, blob)
    assert (r.status, r.attempts, r.error) == ("failed", 3, "engine_died")


def test_a_retry_that_then_succeeds_is_stored(db: DatabaseService) -> None:
    store = MemoryObjectStore()
    blob = store_blob(db, store, b"%PDF z", "application/pdf")
    w = worker(db, store, FakeDocparse([DocparseError(504, "timeout"), result([TextPage(1, "texto")])]))
    w.queue_current_engine()
    assert w.run_next() is not None
    _expire(db)
    w.run_until_empty()
    r = run_of(db, blob)
    assert (r.status, r.attempts, r.is_current) == ("ok", 2, True)


def test_busy_releases_the_run_without_spending_an_attempt(db: DatabaseService) -> None:
    store = MemoryObjectStore()
    blob = store_blob(db, store, b"%PDF w", "application/pdf")
    w = worker(db, store, FakeDocparse([DocparseError(503, "busy", retry_after_s=5)]))
    w.queue_current_engine()
    outcomes = w.run_until_empty()
    assert [o.status for o in outcomes] == ["released"]  # and the loop stops instead of spinning
    r = run_of(db, blob)
    assert (r.status, r.attempts, r.lease_expires_at) == ("queued", 0, None)


def test_a_result_from_another_engine_is_not_stored_under_this_run(db: DatabaseService) -> None:
    store = MemoryObjectStore()
    blob = store_blob(db, store, b"%PDF v", "application/pdf")
    upgraded = Engine(engine={"docling": "3.0"}, config_sha256="c" * 64)
    w = worker(db, store, FakeDocparse([result([TextPage(1, "x")], engine=upgraded)]))
    w.queue_current_engine()
    w.run_until_empty()
    r = run_of(db, blob)
    assert (r.status, r.error) == ("failed", "engine_changed")


def test_a_partial_parse_is_current_while_no_ok_run_exists(db: DatabaseService) -> None:
    store = MemoryObjectStore()
    blob = store_blob(db, store, b"%PDF u", "application/pdf")
    w = worker(db, store, FakeDocparse([result([TextPage(1, "algo")], status="partial")]))
    w.queue_current_engine()
    w.run_until_empty()
    r = run_of(db, blob)
    assert (r.status, r.is_current, list(r.errors)) == ("partial", True, ["ocr"])


def test_a_retry_waits_out_a_backoff_before_it_is_claimed_again(db: DatabaseService) -> None:
    store = MemoryObjectStore()
    store_blob(db, store, b"%PDF backoff", "application/pdf")
    w = worker(db, store, FakeDocparse([DocparseError(502, "engine_died")]))
    w.queue_current_engine()
    assert [o.status for o in w.run_until_empty()] == ["retry"]  # and the loop does not spin on it
    assert w.run_next() is None  # still inside its backoff lease


@pytest.mark.parametrize(
    "windows",
    [
        [result([], page_count=4, truncated=True)],  # "more follows" with no pages would never end
        [result([TextPage(1, "a"), TextPage(2, "b")], page_count=4, truncated=True), result([TextPage(2, "b")])],
        [result([TextPage(1, "a")], page_count=4, truncated=True), result([TextPage(2, "b")], page_count=9)],
        [result([TextPage(2, "b")], page_count=4)],  # does not start at the window's first page
    ],
    ids=["empty-truncated", "overlap", "page-count-changes", "gap"],
)
def test_inconsistent_windows_fail_the_run(db: DatabaseService, windows: list[ParseResult]) -> None:
    store = MemoryObjectStore()
    blob = store_blob(db, store, b"%PDF windows", "application/pdf")
    w = worker(db, store, FakeDocparse(windows), window=2)
    w.queue_current_engine()
    w.run_until_empty()
    r = run_of(db, blob)
    assert (r.status, r.error) == ("failed", "inconsistent_windows")


def test_more_windows_than_the_file_can_have_fail_the_run(db: DatabaseService) -> None:
    store = MemoryObjectStore()
    blob = store_blob(db, store, b"%PDF endless", "application/pdf")
    endless = [result([TextPage(n, "x")], page_count=2, truncated=True) for n in (1, 2, 3)]
    w = worker(db, store, FakeDocparse(endless), window=1)
    w.queue_current_engine()
    w.run_until_empty()
    assert run_of(db, blob).error == "inconsistent_windows"


def test_pages_docparse_left_out_make_the_run_partial(db: DatabaseService) -> None:
    store = MemoryObjectStore()
    blob = store_blob(db, store, b"%PDF short", "application/pdf")
    w = worker(db, store, FakeDocparse([result([TextPage(1, "a")], page_count=3)]))
    w.queue_current_engine()
    w.run_until_empty()
    r = run_of(db, blob)
    assert (r.status, list(r.errors), r.is_current) == ("partial", ["missing_pages"], True)


@pytest.mark.parametrize(("http_status", "error"), [(0, "unreachable:URLError"), (404, "not_found"), (429, "slow")])
def test_no_answer_or_a_status_outside_the_contract_releases_the_run(
    db: DatabaseService, http_status: int, error: str
) -> None:
    store = MemoryObjectStore()
    blob = store_blob(db, store, b"%PDF down", "application/pdf")
    w = worker(db, store, FakeDocparse([DocparseError(http_status, error)]))
    w.queue_current_engine()
    assert [o.status for o in w.run_until_empty()] == ["released"]
    assert (run_of(db, blob).status, run_of(db, blob).attempts) == ("queued", 0)


def test_one_poison_file_does_not_stop_the_queue(db: DatabaseService) -> None:
    lost = blob_key(hashlib.sha256(b"%PDF poison").hexdigest())

    class LosingStore(MemoryObjectStore):
        def open(self, key: str) -> AbstractContextManager[BinaryIO]:
            if key == lost:  # the bytes vanished from the bucket
                raise ObjectNotFoundError(key)
            return super().open(key)

    store = LosingStore()
    poison = store_blob(db, store, b"%PDF poison", "application/pdf")
    good = store_blob(db, store, b"%PDF good", "application/pdf")
    w = worker(db, store, FakeDocparse([result([TextPage(1, "bien")])]))
    w.queue_current_engine()
    outcomes = w.run_until_empty()
    assert [o.status for o in outcomes] == ["retry", "ok"]
    assert (run_of(db, poison).status, run_of(db, poison).error) == ("running", None)  # waiting out its backoff
    assert run_of(db, good).status == "ok"


def test_a_worker_fenced_out_between_windows_writes_nothing_and_goes_on(db: DatabaseService) -> None:
    store = MemoryObjectStore()
    blob = store_blob(db, store, b"%PDF fenced", "application/pdf")

    class Takeover(FakeDocparse):
        def parse(self, data: BinaryIO, **kw: Any) -> ParseResult:
            with db.transaction() as s:  # another worker re-claims the run mid-parse
                s.execute(update(ParseRun).values(attempts=ParseRun.attempts + 1))
            return super().parse(data, **kw)

    w = worker(db, store, Takeover([result([TextPage(1, "a")], page_count=2, truncated=True)]), window=1)
    w.queue_current_engine()
    assert [o.status for o in w.run_until_empty()] == ["fenced"]
    with db.read() as s:
        assert s.scalars(select(ParsedPage)).all() == []
    assert run_of(db, blob).status == "running"


def test_a_window_larger_than_docparse_serves_is_refused(db: DatabaseService) -> None:
    with pytest.raises(ValueError, match="window"):
        worker(db, MemoryObjectStore(), FakeDocparse([]), window=501)
