"""Shared fixtures: the Postgres test database `hif_test`, migrated once, one rolled-back transaction
per test. Under pytest-xdist each worker gets its own `hif_test_<tag>_<worker>` database, created and
dropped around the session: workers share one Postgres instance, and committing tests
(tests/db/importers) would otherwise wipe each other's rows."""

import hashlib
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
MAINTENANCE_DB = "postgres"


def _test_db_name() -> str:
    """Serial runs keep `hif_test`; xdist workers get `hif_test_<tag>_<worker>`. The tag keeps
    parallel worktrees — which also share the Postgres instance — from colliding on worker names."""
    worker = os.environ.get("PYTEST_XDIST_WORKER")
    if worker in (None, "master"):
        return TEST_DB_NAME
    tag = hashlib.sha256(str(ROOT).encode()).hexdigest()[:8]
    return f"{TEST_DB_NAME}_{tag}_{worker}"


def _admin_connect(settings: DatabaseSettings) -> Engine:
    """Autocommit engine on the maintenance DB: CREATE/DROP DATABASE refuse to run in a transaction."""
    return create_engine(settings.url().set(database=MAINTENANCE_DB), isolation_level="AUTOCOMMIT")


def _create_worker_db(settings: DatabaseSettings, name: str) -> None:
    admin = _admin_connect(settings)
    try:
        with admin.connect() as connection:
            exists = connection.exec_driver_sql("SELECT 1 FROM pg_database WHERE datname = %s", (name,)).scalar()
            if not exists:
                connection.exec_driver_sql(f'CREATE DATABASE "{name}"')
    finally:
        admin.dispose()


def _drop_worker_db(settings: DatabaseSettings, name: str) -> None:
    admin = _admin_connect(settings)
    try:
        with admin.connect() as connection:
            connection.exec_driver_sql(f'DROP DATABASE IF EXISTS "{name}" WITH (FORCE)')
    finally:
        admin.dispose()


@pytest.fixture(autouse=True)
def _clean_git_env(monkeypatch: pytest.MonkeyPatch) -> None:
    """Git exports GIT_DIR (and friends) to hooks; without this, a test running under
    `git push` would have its fixture gits operate on this repo instead of temp dirs."""
    for name in [k for k in os.environ if k.startswith("GIT_")]:
        monkeypatch.delenv(name, raising=False)


@pytest.fixture(autouse=True)
def _no_host_aws(monkeypatch: pytest.MonkeyPatch) -> None:
    """boto3 reads ~/.aws: an `aws login` profile there raises MissingDependencyException where a test
    expects its own error, so every test sees no AWS config and fake keys (moto's)."""
    for name in [k for k in os.environ if k.startswith("AWS_")]:
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("AWS_CONFIG_FILE", os.devnull)
    monkeypatch.setenv("AWS_SHARED_CREDENTIALS_FILE", os.devnull)
    monkeypatch.setenv("AWS_ACCESS_KEY_ID", "testing")
    monkeypatch.setenv("AWS_SECRET_ACCESS_KEY", "testing")


@pytest.fixture(scope="session")
def engine() -> Iterator[Engine]:
    name = _test_db_name()
    worker_db = name != TEST_DB_NAME
    settings = DatabaseSettings(name=name)
    try:
        if worker_db:
            _create_worker_db(settings, name)
        eng = make_engine(settings.url())
        config = Config(str(ROOT / "alembic.ini"))
        with eng.begin() as connection:
            if worker_db:
                # initdb gives postgis only to hif_test; worker databases need it before the schema.
                connection.exec_driver_sql("CREATE EXTENSION IF NOT EXISTS postgis")
            config.attributes["connection"] = connection
            command.upgrade(config, "head")
    except OperationalError as exc:
        pytest.fail(f"Postgres is not reachable for {name}: start it with `make db` ({exc.orig})")
    yield eng
    eng.dispose()
    if worker_db:
        _drop_worker_db(settings, name)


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
