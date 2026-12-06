"""Platform fixtures: an HTTP client wired to the per-test database session."""

from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from hif_db.session import get_session
from platform_api.main import create_app


@pytest.fixture
def client(session: Session) -> Iterator[TestClient]:
    app = create_app(worker=False)
    app.dependency_overrides[get_session] = lambda: session
    with TestClient(app) as c:
        yield c
