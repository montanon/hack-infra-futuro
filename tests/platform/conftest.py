"""Platform fixtures: an HTTP client wired to the per-test database session."""

from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from hif_db.session import get_session
from platform_api.api.auth import get_authenticator
from platform_api.main import create_app
from platform_api.services.auth import DevAuthenticator


@pytest.fixture
def client(session: Session) -> Iterator[TestClient]:
    app = create_app()
    app.dependency_overrides[get_session] = lambda: session
    # Route tests are not about authentication: they run as the dev user (ADR-0029; test_auth.py covers it).
    app.dependency_overrides[get_authenticator] = lambda: DevAuthenticator(email="dev@localhost")
    with TestClient(app) as c:
        yield c
