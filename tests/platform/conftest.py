"""Platform fixtures: an HTTP client wired to the per-test database session."""

from collections.abc import Iterator
from contextlib import contextmanager

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from hif_db.service import DatabaseService, get_db, read_session
from hif_db.session import get_session
from platform_api.api.auth import get_authenticator
from platform_api.main import create_app
from platform_api.services.auth import DevAuthenticator


class SessionBoundService(DatabaseService):
    """The service's write block on the per-test session: a savepoint the test's rollback discards,
    committed (released) or rolled back exactly as ``transaction()`` would be."""

    def __init__(self, session: Session) -> None:
        self._session = session

    @contextmanager
    def transaction(self) -> Iterator[Session]:
        with self._session.begin_nested():
            yield self._session


@pytest.fixture
def client(session: Session) -> Iterator[TestClient]:
    app = create_app(worker=False)
    app.dependency_overrides[get_session] = lambda: session
    # Route tests are not about authentication: they run as the dev user (ADR-0029; test_auth.py covers it).
    app.dependency_overrides[get_authenticator] = lambda: DevAuthenticator(email="dev@localhost")
    app.dependency_overrides[read_session] = lambda: session
    app.dependency_overrides[get_db] = lambda: SessionBoundService(session)
    with TestClient(app) as c:
        yield c
