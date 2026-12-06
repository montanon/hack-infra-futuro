"""GET /api/map/projects: the cached encoded answer, its ETag, invalidation and the compact contract."""

from datetime import UTC, date, datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import update
from sqlalchemy.orm import Session
from sqlmodel import col

from hif_db import spatial
from hif_db.models import Expediente, Project
from platform_api.services import map_cache

LON, LAT = -70.6506, -33.4378
BOX = {"west": LON - 0.1, "south": LAT - 0.1, "east": LON + 0.1, "north": LAT + 0.1}
PLAIN = {"Accept-Encoding": "identity"}


@pytest.fixture(autouse=True)
def _fresh_cache() -> None:
    map_cache.clear()


def _add(session: Session, n: int, *, dlat: float = 0.0) -> Project:
    project = Project(key=f"seia:{n}", name=f"Proyecto {n}")
    session.add(project)
    session.flush()
    session.add(
        Expediente(
            project_id=project.id,
            seia_id=n,
            name=f"Expediente {n}",
            instrument="DIA",
            listing_status="Aprobado",
            typology_name="Energia",
            comunas_text="Santiago",
            location=spatial.point(LON + 0.0123456789, LAT + dlat + 0.0000123456789),
            location_quality="surveyed",
            filed_on=date(2022, 1, 1),
        )
    )
    session.flush()
    return project


def test_the_contract_has_every_field_and_five_decimals(client: TestClient, session: Session) -> None:
    project = _add(session, 1)
    body = client.get("/api/map/projects", params=BOX, headers=PLAIN).json()
    (found,) = body["projects"]
    assert found == {
        "id": project.id,
        "seia_id": 1,
        "name": "Expediente 1",
        "lon": round(LON + 0.0123456789, 5),
        "lat": round(LAT + 0.0000123456789, 5),
        "instrument": "DIA",
        "listing_status": "Aprobado",
        "typology_name": "Energia",
        "comunas_text": "Santiago",
        "filed_on": "2022-01-01",
    }
    assert (body["truncated"], body["offshore"]) == (False, 0)


def test_a_hit_returns_the_same_bytes_and_etag_gzipped_or_not(client: TestClient, session: Session) -> None:
    _add(session, 1)
    first = client.get("/api/map/projects", params=BOX, headers=PLAIN)
    again = client.get("/api/map/projects", params=BOX, headers=PLAIN)
    zipped = client.get("/api/map/projects", params=BOX, headers={"Accept-Encoding": "gzip"})
    assert first.content == again.content
    assert first.headers["etag"] == again.headers["etag"] == zipped.headers["etag"]
    assert first.headers["cache-control"] == "no-cache"
    assert zipped.headers["content-encoding"] == "gzip"
    assert zipped.content == first.content  # the client decodes it
    assert len(map_cache._entries) == 1


def test_if_none_match_gets_304_without_a_body(client: TestClient, session: Session) -> None:
    _add(session, 1)
    etag = client.get("/api/map/projects", params=BOX).headers["etag"]
    same = client.get("/api/map/projects", params=BOX, headers={"If-None-Match": etag})
    assert same.status_code == 304
    assert same.content == b""
    assert same.headers["etag"] == etag
    other = client.get("/api/map/projects", params=BOX, headers={"If-None-Match": '"nope"'})
    assert other.status_code == 200


def test_a_new_project_changes_the_answer_and_the_etag(client: TestClient, session: Session) -> None:
    _add(session, 1)
    before = client.get("/api/map/projects", params=BOX, headers=PLAIN)
    _add(session, 2, dlat=0.01)
    after = client.get("/api/map/projects", params=BOX, headers=PLAIN)
    assert after.headers["etag"] != before.headers["etag"]
    assert len(before.json()["projects"]) == 1
    assert len(after.json()["projects"]) == 2
    stale = client.get("/api/map/projects", params=BOX, headers={"If-None-Match": before.headers["etag"]})
    assert stale.status_code == 200


def test_a_changed_expediente_changes_the_answer_and_the_etag(client: TestClient, session: Session) -> None:
    _add(session, 1)
    before = client.get("/api/map/projects", params=BOX, headers=PLAIN)
    # now() is the transaction's start inside a test, so move updated_at the way a later import would.
    session.execute(
        update(Expediente)
        .where(col(Expediente.seia_id) == 1)
        .values(name="Renombrado", updated_at=datetime.now(UTC) + timedelta(seconds=5))
    )
    after = client.get("/api/map/projects", params=BOX, headers=PLAIN)
    assert after.headers["etag"] != before.headers["etag"]
    assert after.json()["projects"][0]["name"] == "Renombrado"


def test_a_malformed_box_is_422_and_not_cached(client: TestClient, session: Session) -> None:
    _add(session, 1)
    response = client.get("/api/map/projects", params={**BOX, "west": LON + 1})
    assert response.status_code == 422
    assert not map_cache._entries
