from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.services import items


def test_health(client: TestClient) -> None:
    assert client.get("/api/health").json() == {"status": "ok"}


def test_create_then_list(client: TestClient) -> None:
    created = client.post("/api/items", json={"name": "  first  "})
    assert created.status_code == 201
    assert created.json()["name"] == "first"
    assert [i["name"] for i in client.get("/api/items").json()] == ["first"]


def test_blank_name_is_rejected(client: TestClient) -> None:
    assert client.post("/api/items", json={"name": "   "}).status_code == 422


def test_list_limit_is_clamped(session: Session) -> None:
    for n in range(3):
        items.create_item(session, f"item {n}")
    assert len(items.list_items(session, limit=0)) == 1
    assert len(items.list_items(session, limit=10_000)) == 3


def test_name_that_fits_once_trimmed_is_accepted(client: TestClient) -> None:
    # ASI-23: 202 characters as sent, 199 after trimming; it used to be rejected with 422.
    response = client.post("/api/items", json={"name": " " + "a" * 199 + "  "})
    assert response.status_code == 201
    assert response.json()["name"] == "a" * 199


def test_name_over_the_limit_after_trimming_is_rejected(client: TestClient) -> None:
    assert client.post("/api/items", json={"name": "  " + "a" * 201 + "  "}).status_code == 422
