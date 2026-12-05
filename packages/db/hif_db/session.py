"""Engine and session factory. The API gets a session per request through ``get_session``."""

from collections.abc import Iterator

from sqlalchemy import create_engine
from sqlalchemy.engine import URL, Engine
from sqlalchemy.orm import Session, sessionmaker

from hif_db.settings import get_database_settings


def make_engine(url: URL | None = None) -> Engine:
    return create_engine(url or get_database_settings().url(), pool_pre_ping=True)


SessionFactory = sessionmaker(bind=make_engine(), expire_on_commit=False)


def get_session() -> Iterator[Session]:
    with SessionFactory() as session:
        yield session
