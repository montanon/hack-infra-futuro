"""DatabaseService on real PostGIS: a write commits or rolls back as a unit; a read never writes."""

from collections.abc import Iterator
from typing import Annotated

import pytest
from fastapi import Depends, FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import func, insert, select
from sqlalchemy.engine import Engine
from sqlalchemy.exc import DBAPIError, IntegrityError

from hif_db.service import DatabaseService, ReadOnlySessionError, get_database_service, get_db
from tests.db.probe import Probe, ProbeBase


class BoomError(Exception):
    pass


@pytest.fixture
def db(engine: Engine) -> Iterator[DatabaseService]:
    """A service on the test database with real, committed probe tables, dropped afterwards."""
    ProbeBase.metadata.drop_all(engine)
    ProbeBase.metadata.create_all(engine)
    try:
        yield DatabaseService(engine=engine)
    finally:
        ProbeBase.metadata.drop_all(engine)


def _probe(ref: str = "1") -> Probe:
    return Probe(source="t", source_ref=ref, name="a", content_sha256="h")


def _count(db: DatabaseService) -> int:
    with db.read() as s:
        return s.scalar(select(func.count()).select_from(Probe)) or 0


def _write_then_fail(db: DatabaseService) -> None:
    with db.transaction() as s:
        s.add(_probe())
        s.flush()  # the row reaches the database inside the transaction...
        raise BoomError


def _flush_in_read(db: DatabaseService) -> None:
    with db.read() as s:
        s.add(_probe())
        s.flush()


def test_write_commits_on_success(db: DatabaseService) -> None:
    with db.transaction() as s:
        s.add(_probe())

    assert _count(db) == 1


def test_write_rolls_back_everything_on_error(db: DatabaseService) -> None:
    with pytest.raises(BoomError):
        _write_then_fail(db)

    assert _count(db) == 0  # ...and is gone after the rollback


def test_read_refuses_to_write(db: DatabaseService) -> None:
    with pytest.raises(ReadOnlySessionError):
        _flush_in_read(db)

    assert _count(db) == 0


def _insert_and_commit_in_read(db: DatabaseService) -> None:
    with db.read() as s:
        s.execute(insert(Probe).values(source="t", source_ref="1", name="a", content_sha256="h", created_at=func.now()))
        s.commit()


def test_read_refuses_core_writes_and_commits(db: DatabaseService) -> None:
    # The flush guard cannot see Core statements (upsert_many uses them); the database must refuse.
    with pytest.raises(DBAPIError, match="read-only transaction"):
        _insert_and_commit_in_read(db)

    assert _count(db) == 0


def test_a_read_leaves_its_pooled_connection_writable(db: DatabaseService) -> None:
    for _ in range(3):  # cycle through the pool: read-only must not stick to a returned connection
        _count(db)
        with db.transaction() as s:
            s.add(_probe(str(_count(db))))

    assert _count(db) == 3


def test_objects_stay_usable_after_the_block(db: DatabaseService) -> None:
    with db.transaction() as s:
        written = _probe()
        s.add(written)
    with db.read() as s:
        read = s.scalars(select(Probe)).one()

    # Not expired: the API serialises after the session has closed.
    assert written.id == read.id
    assert read.name == "a"


def _app(db: DatabaseService) -> FastAPI:
    """An endpoint written the way the apps write: an explicit transaction inside the handler."""
    app = FastAPI()

    @app.post("/probes/{ref}", status_code=201)
    def create(ref: str, service: Annotated[DatabaseService, Depends(get_db)]) -> dict[str, str]:
        with service.transaction() as s:
            s.add(_probe(ref))  # not flushed: the INSERT, and its unique check, run at commit
        return {"ref": ref}

    app.dependency_overrides[get_db] = lambda: db
    return app


def test_a_failed_commit_reaches_the_client_as_an_error(db: DatabaseService) -> None:
    client = TestClient(_app(db), raise_server_exceptions=False)
    assert client.post("/probes/1").status_code == 201

    duplicate = client.post("/probes/1")  # same natural key: the commit violates the unique constraint

    assert duplicate.status_code == 500
    assert _count(db) == 1


def test_the_handler_fails_at_its_own_commit(db: DatabaseService) -> None:
    """The violation surfaces inside the handler, from transaction()'s commit, not from a flush or a
    dependency teardown. This pins the pattern; it cannot show how other FastAPI versions order a
    yield dependency's teardown, which is why writes never commit there."""
    client = TestClient(_app(db))
    client.post("/probes/1")

    with pytest.raises(IntegrityError) as caught:
        client.post("/probes/1")

    frames = [entry.name for entry in caught.traceback]
    assert "create" in frames
    assert "commit" in frames


def test_sessions_use_the_service_engine(db: DatabaseService) -> None:
    with db.read() as r, db.transaction() as w:
        assert r.get_bind() is db.engine
        assert w.get_bind() is db.engine


def test_one_service_per_process() -> None:
    assert get_database_service() is get_database_service()
    assert get_db() is get_database_service()


def test_postgis_is_reachable_through_the_service(db: DatabaseService) -> None:
    with db.read() as s:
        assert s.scalar(select(func.postgis_version()))
