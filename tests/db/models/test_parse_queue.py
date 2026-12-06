"""HIF-104: the parse_run work queue on real Postgres, in committed transactions. Claims, leases and fencing,
the end of a run, and which run is current. Synthetic data only."""

from collections.abc import Iterator
from datetime import timedelta
from typing import Any

import pytest
from sqlalchemy import Table, delete, func, select, update
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session
from sqlmodel import col

from hif_db.models import Blob, ParseRun
from hif_db.repositories import ParseRunRepository
from hif_db.service import DatabaseService
from tests.db.models.test_document_text import (
    C1,
    CHUNKS,
    E1,
    E2,
    E3,
    ENGINE_JSON,
    LEASE,
    PAGES,
    chunks,
    finish,
    pages,
    stored_blob,
    stored_run,
)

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
