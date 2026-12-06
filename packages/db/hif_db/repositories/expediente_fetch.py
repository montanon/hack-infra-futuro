"""The on-demand expediente fetch queue (HIF-228, ADR-0036): the API enqueues, one worker claims."""

from datetime import timedelta

from sqlalchemy import func, select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session
from sqlmodel import col

from hif_db.models import ExpedienteFetch

TERMINAL = ("done", "failed", "blocked")


class ExpedienteFetchRepository:
    def __init__(self, session: Session) -> None:
        self.session = session

    def get(self, seia_id: int) -> ExpedienteFetch | None:
        return self.session.scalars(
            select(ExpedienteFetch).where(col(ExpedienteFetch.seia_id) == seia_id)
        ).one_or_none()

    def request(self, seia_id: int) -> ExpedienteFetch:
        """Enqueue the expediente; one that already has a row (any status) is returned unchanged."""
        self.session.execute(
            insert(ExpedienteFetch).values(seia_id=seia_id).on_conflict_do_nothing(index_elements=["seia_id"])
        )
        found = self.get(seia_id)
        if found is None:
            raise LookupError(f"expediente_fetch {seia_id} vanished after its insert")
        return found

    def retry(self, seia_id: int) -> ExpedienteFetch | None:
        """Put a failed or blocked fetch back in the queue; any other status is left as it is."""
        self.session.execute(
            update(ExpedienteFetch)
            .where(col(ExpedienteFetch.seia_id) == seia_id, col(ExpedienteFetch.status).in_(("failed", "blocked")))
            .values(
                status="pending",
                error=None,
                documents_done=0,
                documents_total=None,
                requested_at=func.now(),
                started_at=None,
                finished_at=None,
            )
            .execution_options(synchronize_session=False)
        )
        found = self.get(seia_id)
        if found is not None:
            self.session.refresh(found)
        return found

    def claim_next(self) -> ExpedienteFetch | None:
        """Take the oldest pending fetch and mark it running; concurrent workers skip each other's row."""
        row = self.session.scalars(
            select(ExpedienteFetch)
            .where(col(ExpedienteFetch.status) == "pending")
            .order_by(col(ExpedienteFetch.requested_at), col(ExpedienteFetch.id))
            .limit(1)
            .with_for_update(skip_locked=True)
        ).one_or_none()
        if row is None:
            return None
        self._update(row.id, status="running", started_at=func.now())
        return row

    def set_total(self, fetch_id: int, total: int) -> None:
        self._update(fetch_id, documents_total=total)

    def increment_done(self, fetch_id: int, by: int = 1) -> None:
        self._update(fetch_id, documents_done=col(ExpedienteFetch.documents_done) + by)

    def finish(self, fetch_id: int, status: str, error: str | None = None) -> None:
        if status not in TERMINAL:
            raise ValueError(f"a fetch finishes as one of {TERMINAL}, not {status!r}")
        self._update(fetch_id, status=status, error=error, finished_at=func.now())

    def worker_active_within(self, window: timedelta) -> bool:
        """A fetch is running, or one started or finished within ``window``: a worker is taking the queue."""
        since = func.now() - window
        found = self.session.scalar(
            select(col(ExpedienteFetch.id))
            .where(
                (col(ExpedienteFetch.status) == "running")
                | (col(ExpedienteFetch.started_at) >= since)
                | (col(ExpedienteFetch.finished_at) >= since)
            )
            .limit(1)
        )
        return found is not None

    def pending_count(self) -> int:
        count = self.session.scalar(
            select(func.count()).select_from(ExpedienteFetch).where(col(ExpedienteFetch.status) == "pending")
        )
        return count or 0

    def _update(self, fetch_id: int, **values: object) -> None:
        self.session.execute(
            update(ExpedienteFetch)
            .where(col(ExpedienteFetch.id) == fetch_id)
            .values(**values)
            .execution_options(synchronize_session=False)
        )
        row = self.session.get(ExpedienteFetch, fetch_id)
        if row is not None:
            self.session.refresh(row)
