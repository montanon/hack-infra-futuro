"""GET /api/similares at the edge: input validation and the inventory identity of each similar (HIF-226)."""

from collections.abc import Callable
from datetime import date

from fastapi.testclient import TestClient

from hif_db.models import Expediente as SeiaProject

QUERY = {"lon": "-70.66", "lat": "-33.44", "letra_tipologia": "x.1", "comuna": "Pudahuel"}


# ── Validation at the edge (green today) ──────────────────────────────────────


def test_missing_lon_is_rejected(client: TestClient) -> None:
    params = {k: v for k, v in QUERY.items() if k != "lon"}
    assert client.get("/api/similares", params=params).status_code == 422


def test_a_non_numeric_lat_is_rejected(client: TestClient) -> None:
    assert client.get("/api/similares", params=QUERY | {"lat": "abc"}).status_code == 422


def test_an_empty_tipologia_is_rejected(client: TestClient) -> None:
    assert client.get("/api/similares", params=QUERY | {"letra_tipologia": ""}).status_code == 422


def test_a_lat_out_of_range_is_rejected(client: TestClient) -> None:
    assert client.get("/api/similares", params=QUERY | {"lat": "91"}).status_code == 422


def test_a_non_positive_inversion_is_rejected(client: TestClient) -> None:
    assert client.get("/api/similares", params=QUERY | {"inversion_us": "0"}).status_code == 422


# ── Inventory identity (HIF-226) ──────────────────────────────────────────────


def test_each_similar_carries_its_inventory_identity(
    client: TestClient, make_project: Callable[..., SeiaProject]
) -> None:
    make_project(
        id_expediente="2143763121",
        letra_tipologia="x.1",
        comunas="Pudahuel",
        name="Parque Solar Sintético",
        titular_name="Titular Sintético SpA",
        typology_name="Generación de energía",
        filed_on=date(2021, 3, 2),
    )
    body = client.get("/api/similares", params=QUERY).json()
    similar = next(s for s in body["similars"] if s["id_expediente"] == "2143763121")
    assert similar["name"] == "Parque Solar Sintético"
    assert similar["titular"] == "Titular Sintético SpA"
    assert similar["typology_name"] == "Generación de energía"
    assert similar["presented_year"] == 2021
