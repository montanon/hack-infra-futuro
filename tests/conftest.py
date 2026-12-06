"""Shared fixtures: the Postgres test database `hif_test`, migrated once, one rolled-back transaction per test."""

import os
from collections.abc import Iterator
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine
from sqlalchemy.engine import URL, Engine
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session

from hif_db.session import make_engine
from hif_db.settings import DatabaseSettings

ROOT = Path(__file__).resolve().parents[1]
TEST_DB_NAME = "hif_test"


@pytest.fixture(autouse=True)
def _clean_git_env(monkeypatch: pytest.MonkeyPatch) -> None:
    """Git exports GIT_DIR (and friends) to hooks; without this, a test running under
    `git push` would have its fixture gits operate on this repo instead of temp dirs."""
    for name in [k for k in os.environ if k.startswith("GIT_")]:
        monkeypatch.delenv(name, raising=False)


@pytest.fixture(scope="session")
def engine() -> Iterator[Engine]:
    eng = make_engine(DatabaseSettings(name=TEST_DB_NAME).url())
    config = Config(str(ROOT / "alembic.ini"))
    try:
        with eng.begin() as connection:
            config.attributes["connection"] = connection
            command.upgrade(config, "head")
    except OperationalError as exc:
        pytest.fail(f"Postgres is not reachable for {TEST_DB_NAME}: start it with `make db` ({exc.orig})")
    yield eng
    eng.dispose()


@pytest.fixture
def session(engine: Engine) -> Iterator[Session]:
    with engine.connect() as connection:
        transaction = connection.begin()
        s = Session(bind=connection, join_transaction_mode="create_savepoint", expire_on_commit=False)
        try:
            yield s
        finally:
            s.close()
            transaction.rollback()


@pytest.fixture
def unreachable_session() -> Iterator[Session]:
    eng = create_engine(
        URL.create("postgresql+psycopg", username="nobody", host="127.0.0.1", port=1, database="nowhere"),
        connect_args={"connect_timeout": 2},
    )
    with Session(eng) as s:
        yield s
    eng.dispose()
