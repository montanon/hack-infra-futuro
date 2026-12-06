"""The session the starter ``items`` routes use, now taken from the process-wide ``DatabaseService``.

New code depends on ``hif_db.service.read_session`` for reads, and on ``get_db`` plus an explicit
``with db.transaction():`` for writes.
"""

from collections.abc import Iterator

from sqlalchemy.orm import Session

from hif_db.service import get_database_service, make_engine

__all__ = ["get_session", "make_engine"]


def get_session() -> Iterator[Session]:
    with get_database_service().session() as session:
        yield session
