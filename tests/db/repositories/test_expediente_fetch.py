"""HIF-228: the expediente fetch queue (ADR-0035): one row per expediente, claimed by one worker."""

from sqlalchemy import func, select
from sqlalchemy.orm import Session
from sqlmodel import col

from hif_db.models import ExpedienteFetch
from hif_db.repositories import ExpedienteFetchRepository


def test_request_is_idempotent(session: Session) -> None:
    repo = ExpedienteFetchRepository(session)
    first = repo.request(77)
    second = repo.request(77)

    assert first.id == second.id
    assert (
        session.scalar(select(func.count()).select_from(ExpedienteFetch).where(col(ExpedienteFetch.seia_id) == 77)) == 1
    )
    assert (first.status, first.documents_done, first.documents_total) == ("pending", 0, None)


def test_request_leaves_an_existing_row_unchanged(session: Session) -> None:
    repo = ExpedienteFetchRepository(session)
    row = repo.request(5)
    repo.finish(row.id, "failed", "boom")

    again = repo.request(5)

    assert (again.status, again.error) == ("failed", "boom")


def test_claim_next_takes_the_oldest_pending_and_marks_it_running(session: Session) -> None:
    repo = ExpedienteFetchRepository(session)
    old = repo.request(1)
    repo.request(2)
    repo.finish(repo.request(3).id, "done")

    claimed = repo.claim_next()

    assert claimed is not None
    assert (claimed.id, claimed.status) == (old.id, "running")
    assert claimed.started_at is not None
    second = repo.claim_next()
    assert second is not None
    assert second.seia_id == 2
    assert repo.claim_next() is None  # nothing pending is left; done and running rows are skipped


def test_progress_and_finish_update_the_row(session: Session) -> None:
    repo = ExpedienteFetchRepository(session)
    row = repo.request(9)

    repo.set_total(row.id, 10)
    repo.increment_done(row.id)
    repo.increment_done(row.id, by=3)
    assert (row.documents_total, row.documents_done) == (10, 4)

    repo.finish(row.id, "done")
    assert (row.status, row.error) == ("done", None)
    assert row.finished_at is not None


def test_retry_only_from_failed_or_blocked(session: Session) -> None:
    repo = ExpedienteFetchRepository(session)
    row = repo.request(4)
    repo.set_total(row.id, 3)
    repo.increment_done(row.id, by=2)

    running = repo.claim_next()
    assert running is not None
    unchanged = repo.retry(4)
    assert unchanged is not None
    assert (unchanged.status, unchanged.documents_done) == ("running", 2)

    repo.finish(row.id, "blocked", "challenge")
    retried = repo.retry(4)
    assert retried is not None
    assert (retried.status, retried.error, retried.documents_done, retried.documents_total) == (
        "pending",
        None,
        0,
        None,
    )
    assert (retried.started_at, retried.finished_at) == (None, None)
    assert repo.retry(404) is None


def test_pending_count(session: Session) -> None:
    repo = ExpedienteFetchRepository(session)
    repo.request(1)
    repo.request(2)
    repo.finish(repo.request(3).id, "done")

    assert repo.pending_count() == 2
