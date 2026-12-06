"""The one owner of the database engine in a process, and the two ways to get a session from it.

- ``read()``: a session for queries, in a READ ONLY transaction: the ORM refuses to flush and Postgres
  refuses any other write, so nothing it does can be committed.
- ``transaction()``: a session in one transaction: it commits when the block ends normally and rolls
  back, re-raising, when it raises. Repositories never commit; this block does.

Writes are explicit: a handler or service opens ``with db.transaction():`` itself, so the commit
happens before it returns and a failed commit becomes an error response. A FastAPI yield dependency
is never used to commit: when its teardown runs relative to the response has changed between
FastAPI versions. The dependency ``get_db`` only hands out the service.

Objects loaded in either block stay usable after it ends (``expire_on_commit=False``), so the API
can serialise them after the session is closed.
"""

from collections.abc import Iterator
from contextlib import contextmanager
from functools import lru_cache
from typing import Any

from sqlalchemy import create_engine, event
from sqlalchemy.engine import URL, Engine
from sqlalchemy.orm import Session, UOWTransaction, sessionmaker

from hif_db.settings import get_database_settings

READ_ONLY = "hif_read_only"


class ReadOnlySessionError(RuntimeError):
    """Something tried to write through a read session; use ``DatabaseService.transaction()``."""


def make_engine(url: URL | str | None = None) -> Engine:
    return create_engine(url or get_database_settings().url(), pool_pre_ping=True)


class DatabaseService:
    def __init__(self, url: URL | str | None = None, *, engine: Engine | None = None) -> None:
        self.engine = engine if engine is not None else make_engine(url)
        self._sessions = sessionmaker(bind=self.engine, expire_on_commit=False)

    def session(self) -> Session:
        """A plain session the caller manages; prefer ``read()`` or ``transaction()``."""
        return self._sessions()

    @contextmanager
    def read(self) -> Iterator[Session]:
        # Closing (not rolling back) ends the transaction without a commit and keeps loaded objects
        # usable: a rollback would expire them.
        with self._sessions() as session:
            session.info[READ_ONLY] = True
            # The flush guard below only sees ORM writes; a READ ONLY transaction makes Postgres refuse
            # Core statements too (upserts, deletes), even if the caller commits. The option is reset
            # when the connection goes back to the pool.
            session.connection(execution_options={"postgresql_readonly": True})
            yield session

    @contextmanager
    def transaction(self) -> Iterator[Session]:
        """One transaction. Do not call ``commit()`` or ``rollback()`` inside: the block ends it."""
        with self._sessions() as session, session.begin():
            yield session

    def dispose(self) -> None:
        self.engine.dispose()


@event.listens_for(Session, "before_flush")
def _refuse_flush_in_read_session(session: Session, _flush_context: UOWTransaction, _instances: Any) -> None:
    if session.info.get(READ_ONLY):
        raise ReadOnlySessionError("this session is read-only: write inside DatabaseService.transaction()")


@lru_cache(maxsize=1)
def get_database_service() -> DatabaseService:
    """The process-wide service, configured from ``DB_*`` (environment or ``.env``)."""
    return DatabaseService()


def read_session() -> Iterator[Session]:
    """FastAPI dependency: a read session for the request (it never commits, so teardown timing is moot)."""
    with get_database_service().read() as session:
        yield session


def get_db() -> DatabaseService:
    """FastAPI dependency: the service, for handlers that open ``transaction()`` themselves."""
    return get_database_service()
