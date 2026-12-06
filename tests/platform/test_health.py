from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from hif_db.session import get_session
from platform_api.main import create_app


def test_health_reports_the_database_as_ok(client: TestClient) -> None:
    assert client.get("/api/health").json() == {"status": "ok", "database": "ok"}


def test_health_is_503_when_the_database_is_unreachable(unreachable_session: Session) -> None:
    app = create_app(worker=False)
    app.dependency_overrides[get_session] = lambda: unreachable_session
    assert TestClient(app).get("/api/health").status_code == 503
