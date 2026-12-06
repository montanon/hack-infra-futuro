"""GET /api/projects (near a point) and GET /api/projects/{id} on real PostGIS, with synthetic rows: no
INE geometry or snapshot data in the tests."""

from dataclasses import dataclass
from datetime import date
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from hif_db import spatial
from hif_db.models import Comuna, Expediente, ExpedienteComuna, Project, Region
from tests.platform.map_rows import map_rows

# Plaza de Armas, Santiago; one degree of latitude is about 111 km.
LON, LAT = -70.6506, -33.4378


@dataclass(frozen=True)
class Seeded:
    near: Project  # ~1.1 km north
    nearer: Project  # ~0.55 km south
    far: Project  # ~111 km south
    placeholder: Project  # whole-degree stand-in, at the point itself
    folded: Project  # folded into ``near``, with an expediente ~0.2 km away


def _expediente(
    session: Session, project: Project, seia_id: int, *, dlat: float, quality: str = "surveyed", filed: date
) -> Expediente:
    expediente = Expediente(
        project_id=project.id,
        seia_id=seia_id,
        name=f"Expediente {seia_id}",
        instrument="DIA",
        listing_status="Aprobado",
        location=spatial.point(LON, LAT + dlat),
        location_quality=quality,
        region_label="RM",
        filed_on=filed,
    )
    session.add(expediente)
    session.flush()
    return expediente


@pytest.fixture
def seeded(session: Session) -> Seeded:
    rm = Region(code=13, name="Metropolitana de Santiago", roman="RM")
    session.add(rm)
    session.flush()
    santiago = Comuna(cut="13101", region_code=13, name="Santiago", name_key="santiago")
    providencia = Comuna(cut="13123", region_code=13, name="Providencia", name_key="providencia")
    session.add_all([santiago, providencia])
    projects = [Project(key=f"seia:{n}", name=f"Proyecto {n}") for n in range(1, 5)]
    session.add_all(projects)
    session.flush()
    near, nearer, far, placeholder = projects
    folded = Project(key="seia:5", name="Proyecto 5", merged_into_id=near.id, merge_basis="curated")
    session.add(folded)
    session.flush()
    first = _expediente(session, near, 1, dlat=0.01, filed=date(2020, 1, 1))
    _expediente(session, nearer, 2, dlat=-0.005, filed=date(2021, 1, 1))
    _expediente(session, far, 3, dlat=-1.0, filed=date(2021, 1, 1))
    _expediente(session, placeholder, 4, dlat=0.0, quality="placeholder", filed=date(2021, 1, 1))
    second = _expediente(session, folded, 5, dlat=0.002, filed=date(2023, 6, 1))
    session.add_all(
        [
            ExpedienteComuna(expediente_id=first.id, comuna_cut="13101", basis="listed"),
            ExpedienteComuna(expediente_id=second.id, comuna_cut="13123", basis="listed"),
            ExpedienteComuna(expediente_id=second.id, comuna_cut="13101", basis="listed"),
        ]
    )
    session.flush()
    return Seeded(near, nearer, far, placeholder, folded)


def _near(client: TestClient, **params: float) -> list[dict[str, object]]:
    response = client.get("/api/projects", params={"lon": LON, "lat": LAT, **params})
    assert response.status_code == 200, response.text
    body: list[dict[str, object]] = response.json()
    return body


# ── near a point ───────────────────────────────────────────────────────────────


def test_projects_near_a_point_come_nearest_first_with_their_distance(client: TestClient, seeded: Seeded) -> None:
    found = _near(client, radius_m=5_000)

    # The folded project's expediente (0.2 km) counts for its group, under the root's id and name.
    assert [p["id"] for p in found] == [seeded.near.id, seeded.nearer.id]
    assert [round(float(str(p["distance_m"])), -1) for p in found] == [220.0, 550.0]
    first = found[0]
    assert first["name"] == "Proyecto 1"
    assert first["expediente"] == {
        "seia_id": 5,
        "name": "Expediente 5",
        "instrument": "DIA",
        "listing_status": "Aprobado",
        "filed_on": "2023-06-01",
        "url": None,
    }
    assert (round(float(str(first["lon"])), 4), round(float(str(first["lat"])), 4)) == (LON, round(LAT + 0.002, 4))


def test_a_placeholder_point_is_never_near_anything(client: TestClient, seeded: Seeded) -> None:
    assert seeded.placeholder.id not in [p["id"] for p in _near(client, radius_m=200_000)]


def test_the_radius_and_the_limit_bound_the_list(client: TestClient, seeded: Seeded) -> None:
    assert len(_near(client, radius_m=200_000)) == 3  # near, nearer and far
    assert [p["id"] for p in _near(client, radius_m=200_000, limit=1)] == [seeded.near.id]


def test_nothing_near_is_an_empty_list(client: TestClient, seeded: Seeded) -> None:
    assert client.get("/api/projects", params={"lon": -109.35, "lat": -27.12, "radius_m": 1_000}).json() == []


@pytest.mark.parametrize(
    "params",
    [
        {"lon": LON},  # no latitude
        {"lon": LON, "lat": 91},
        {"lon": -181, "lat": LAT},
        {"lon": LON, "lat": LAT, "radius_m": 0},
        {"lon": LON, "lat": LAT, "radius_m": 200_001},
        {"lon": LON, "lat": LAT, "limit": 0},
        {"lon": LON, "lat": LAT, "limit": 101},
        {"lon": "west", "lat": LAT},
    ],
)
def test_bad_input_is_422(client: TestClient, params: dict[str, float | str]) -> None:
    assert client.get("/api/projects", params=params).status_code == 422


# ── one project ────────────────────────────────────────────────────────────────


def test_a_project_has_its_expedientes_comunas_and_region(client: TestClient, seeded: Seeded) -> None:
    response = client.get(f"/api/projects/{seeded.near.id}")

    assert response.status_code == 200
    body = response.json()
    assert (body["id"], body["name"]) == (seeded.near.id, "Proyecto 1")
    assert [e["seia_id"] for e in body["expedientes"]] == [5, 1]  # the folded one's too, newest first
    assert [c["cut"] for c in body["comunas"]] == ["13101", "13123"]  # each once
    assert body["regions"] == [{"code": 13, "name": "Metropolitana de Santiago", "roman": "RM"}]
    assert body["expedientes"][1]["lat"] == pytest.approx(LAT + 0.01)


def test_a_folded_project_answers_with_the_one_it_was_folded_into(client: TestClient, seeded: Seeded) -> None:
    assert client.get(f"/api/projects/{seeded.folded.id}").json()["id"] == seeded.near.id


def test_a_placeholder_point_is_not_given_as_a_location(client: TestClient, seeded: Seeded) -> None:
    (expediente,) = client.get(f"/api/projects/{seeded.placeholder.id}").json()["expedientes"]

    assert (expediente["location_quality"], expediente["lon"], expediente["lat"]) == ("placeholder", None, None)


def test_a_project_without_comunas_has_empty_lists(client: TestClient, seeded: Seeded) -> None:
    body = client.get(f"/api/projects/{seeded.far.id}").json()

    assert (body["comunas"], body["regions"]) == ([], [])


def test_a_missing_project_is_404(client: TestClient, seeded: Seeded) -> None:
    missing = max(p.id for p in (seeded.near, seeded.nearer, seeded.far, seeded.placeholder, seeded.folded)) + 1

    assert client.get(f"/api/projects/{missing}").status_code == 404


@pytest.mark.parametrize("project_id", ["0", "99999999999999999999", "abc"])
def test_an_impossible_project_id_is_422(client: TestClient, project_id: str) -> None:
    assert client.get(f"/api/projects/{project_id}").status_code == 422


# ── in a box (the map) ─────────────────────────────────────────────────────────
BOX = {"west": LON - 0.1, "south": LAT - 0.1, "east": LON + 0.1, "north": LAT + 0.1}


def _map(client: TestClient, **params: float) -> dict[str, Any]:
    response = client.get("/api/map/projects", params={**BOX, **params})
    assert response.status_code == 200, response.text
    body: dict[str, Any] = response.json()
    return body


def _ids(body: dict[str, Any]) -> set[int]:
    return {int(p["id"]) for p in map_rows(body)}


def test_the_map_has_one_point_per_project_in_the_box(client: TestClient, seeded: Seeded) -> None:
    body = _map(client)
    assert _ids(body) == {seeded.near.id, seeded.nearer.id}  # not far, not the placeholder
    assert body["truncated"] is False


def test_a_folded_project_is_drawn_once_at_its_newest_expediente(client: TestClient, seeded: Seeded) -> None:
    (group,) = [p for p in map_rows(_map(client)) if p["id"] == seeded.near.id]
    assert group["name"] == "Expediente 5"
    assert group["seia_id"] == 5  # the ficha opens the expediente the point is drawn at
    assert group["filed_year"] == 2023
    assert group["lat"] == pytest.approx(LAT + 0.002)
    assert group["listing_status"] == "Aprobado"


def test_the_limit_cuts_the_map_and_says_so(client: TestClient, seeded: Seeded) -> None:
    body = _map(client, limit=1)
    assert len(_ids(body)) == 1
    assert body["truncated"] is True


def test_an_empty_box_is_an_empty_map(client: TestClient, seeded: Seeded) -> None:
    body = _map(client, west=10.0, south=10.0, east=11.0, north=11.0)
    assert (body["count"], map_rows(body), body["truncated"], body["offshore"]) == (0, [], False, 0)
    assert body["listing_status"] == {"values": [], "codes": []}


def test_an_offshore_point_is_left_off_the_map_and_counted(
    client: TestClient, session: Session, seeded: Seeded
) -> None:
    at_sea = Project(key="seia:6", name="Proyecto 6")
    session.add(at_sea)
    session.flush()
    _expediente(session, at_sea, 6, dlat=0.03, quality="offshore", filed=date(2022, 1, 1))
    # A drawn project with a stray point at sea is drawn, not counted as left out.
    _expediente(session, seeded.nearer, 7, dlat=0.04, quality="offshore", filed=date(2022, 1, 1))

    body = _map(client)

    assert at_sea.id not in _ids(body)
    assert seeded.nearer.id in _ids(body)
    assert body["offshore"] == 1
    assert at_sea.id not in {p["id"] for p in _near(client, radius_m=50_000)}


@pytest.mark.parametrize(
    "params",
    [
        {"west": -70.0, "east": -71.0},  # west past east
        {"south": -33.0, "north": -34.0},  # south past north
        {"west": -200.0},
        {"limit": 0},
    ],
)
def test_a_malformed_box_is_422(client: TestClient, params: dict[str, float]) -> None:
    assert client.get("/api/map/projects", params={**BOX, **params}).status_code == 422


def test_the_map_is_gzipped_when_the_client_accepts_it(client: TestClient, session: Session) -> None:
    projects = [Project(key=f"seia:{n}", name=f"Proyecto comprimible {n}") for n in range(100, 160)]
    session.add_all(projects)
    session.flush()
    for n, project in enumerate(projects):
        _expediente(session, project, 100 + n, dlat=n * 0.001, filed=date(2022, 1, 1))

    plain = client.get("/api/map/projects", params=BOX, headers={"Accept-Encoding": "identity"})
    gzipped = client.get("/api/map/projects", params=BOX, headers={"Accept-Encoding": "gzip"})

    assert "content-encoding" not in plain.headers
    assert gzipped.headers["content-encoding"] == "gzip"
    assert gzipped.json() == plain.json()  # the client decodes it to the same body
    assert plain.json()["count"] == len(projects)
    assert gzipped.num_bytes_downloaded * 3 < plain.num_bytes_downloaded


def test_a_small_response_is_not_gzipped(client: TestClient) -> None:
    response = client.get("/api/health", headers={"Accept-Encoding": "gzip"})
    assert "content-encoding" not in response.headers
