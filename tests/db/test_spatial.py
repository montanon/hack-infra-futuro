"""Spatial queries on SpatialRepository, on a geography point column with a GiST index (real PostGIS)."""

import math
from typing import Any, ClassVar

import pytest
from sqlalchemy import Select, func, insert, select
from sqlalchemy.orm import Session
from sqlmodel import col

from hif_db.spatial_repository import SpatialRepository
from tests.db.probe import GeoProbe, GeoProbeRepository, ProbeBase

# Plaza de Armas, Santiago, and points due north of it. One degree of latitude is about 111 km.
PLAZA = (-70.6506, -33.4378)


def _at(name: str, lon: float, lat: float, quality: str = "surveyed") -> GeoProbe:
    return GeoProbe(name=name, quality=quality, location=f"SRID=4326;POINT({lon} {lat})")


@pytest.fixture
def geo(session: Session) -> GeoProbeRepository:
    ProbeBase.metadata.create_all(session.connection())
    repo = GeoProbeRepository(session)
    lon, lat = PLAZA
    for name, dlat in [("far", 0.05), ("plaza", 0.0), ("near", 0.001), ("mid", 0.01)]:
        repo.add(_at(name, lon, lat + dlat))
    return repo


def test_within_radius_returns_nearest_first_with_distances(geo: GeoProbeRepository) -> None:
    found = geo.within_radius(*PLAZA, radius_m=2_000, limit=10)

    assert [p.name for p, _ in found] == ["plaza", "near", "mid"]
    distances = [d for _, d in found]
    assert distances[0] == pytest.approx(0, abs=0.01)
    assert distances[1] == pytest.approx(111, rel=0.02)  # 0.001 degrees of latitude
    assert distances[2] == pytest.approx(1_109, rel=0.02)


def test_within_radius_respects_the_limit(geo: GeoProbeRepository) -> None:
    assert [p.name for p, _ in geo.within_radius(*PLAZA, radius_m=100_000, limit=2)] == ["plaza", "near"]


def test_within_radius_applies_an_extra_filter(geo: GeoProbeRepository) -> None:
    lon, lat = PLAZA
    geo.add(_at("guessed", lon, lat + 0.0005, quality="comuna_centroid"))

    found = geo.within_radius(*PLAZA, radius_m=2_000, limit=10, where=[col(GeoProbe.quality) == "surveyed"])

    assert "guessed" not in [p.name for p, _ in found]
    assert len(found) == 3


def test_within_radius_breaks_distance_ties_by_id(geo: GeoProbeRepository) -> None:
    lon, lat = PLAZA
    first = geo.add(_at("twin-a", lon, lat - 0.02))
    second = geo.add(_at("twin-b", lon, lat - 0.02))

    found = [p for p, _ in geo.within_radius(lon, lat - 0.02, radius_m=10, limit=10)]

    assert [p.id for p in found] == [first.id, second.id]


def test_within_radius_finds_nothing_far_away(geo: GeoProbeRepository) -> None:
    assert geo.within_radius(-109.35, -27.11, radius_m=5_000, limit=10) == []  # Rapa Nui


def test_in_bbox_returns_what_is_inside(geo: GeoProbeRepository) -> None:
    lon, lat = PLAZA

    found = geo.in_bbox(west=lon - 0.01, south=lat - 0.001, east=lon + 0.01, north=lat + 0.02, limit=10)

    assert sorted(p.name for p in found) == ["mid", "near", "plaza"]


def test_in_bbox_respects_the_limit_and_the_filter(geo: GeoProbeRepository) -> None:
    lon, lat = PLAZA
    box: dict[str, Any] = {"west": lon - 1, "south": lat - 1, "east": lon + 1, "north": lat + 1}

    assert len(geo.in_bbox(**box, limit=2)) == 2
    assert geo.in_bbox(**box, limit=10, where=[col(GeoProbe.quality) == "none"]) == []


@pytest.mark.parametrize(
    ("kwargs", "message"),
    [
        ({"lon": -200.0, "lat": 0.0, "radius_m": 10, "limit": 1}, "longitude"),
        ({"lon": 0.0, "lat": 91.0, "radius_m": 10, "limit": 1}, "latitude"),
        ({"lon": 0.0, "lat": 0.0, "radius_m": 0, "limit": 1}, "radius"),
        ({"lon": 0.0, "lat": 0.0, "radius_m": 10, "limit": 0}, "limit"),
    ],
)
def test_within_radius_refuses_bad_input(geo: GeoProbeRepository, kwargs: dict[str, Any], message: str) -> None:
    with pytest.raises(ValueError, match=message):
        geo.within_radius(**kwargs)


@pytest.mark.parametrize(
    ("box", "message"),
    [
        ({"west": 1.0, "south": 0.0, "east": 0.0, "north": 1.0}, "west"),
        ({"west": 0.0, "south": 1.0, "east": 1.0, "north": 0.0}, "south"),
        ({"west": -181.0, "south": 0.0, "east": 0.0, "north": 1.0}, "longitude"),
        ({"west": 0.0, "south": -91.0, "east": 1.0, "north": 1.0}, "latitude"),
    ],
)
def test_in_bbox_refuses_bad_boxes(geo: GeoProbeRepository, box: dict[str, Any], message: str) -> None:
    with pytest.raises(ValueError, match=message):
        geo.in_bbox(**box, limit=1)


def test_a_spatial_repository_must_name_its_geography_column() -> None:
    with pytest.raises(TypeError, match="must name"):

        class Unnamed(SpatialRepository[GeoProbe]):
            model = GeoProbe


def test_a_spatial_repository_does_not_inherit_another_table_s_column() -> None:
    with pytest.raises(TypeError, match="must name"):

        class Other(GeoProbeRepository):
            model = GeoProbe


def test_a_spatial_repository_names_a_real_column() -> None:
    with pytest.raises(TypeError, match="'locaton' is not a column"):

        class Typo(SpatialRepository[GeoProbe]):
            model = GeoProbe
            geo_column: ClassVar[str] = "locaton"


def test_an_abstract_spatial_layer_needs_no_column() -> None:
    class Layer(SpatialRepository[GeoProbe]):
        pass

    assert "geo_column" not in Layer.__dict__


def _plan(session: Session, statement: Select[*tuple[Any, ...]]) -> str:
    compiled = statement.compile(dialect=session.get_bind().dialect)
    rows = session.connection().exec_driver_sql("EXPLAIN " + str(compiled), compiled.params).all()
    return "\n".join(row[0] for row in rows)


def test_radius_and_box_queries_use_the_gist_index(geo: GeoProbeRepository, session: Session) -> None:
    lon, lat = PLAZA
    grid = [
        {
            "name": f"g{i}-{j}",
            "quality": "surveyed",
            "location": f"SRID=4326;POINT({lon - 1 + i / 30} {lat - 1 + j / 30})",
        }
        for i in range(60)
        for j in range(60)
    ]
    session.execute(insert(GeoProbe), grid)
    session.connection().exec_driver_sql("ANALYZE geo_probe")

    surveyed = [col(GeoProbe.quality) == "surveyed"]  # Q1 filters on location quality too
    radius_plan = _plan(session, geo.within_radius_stmt(*PLAZA, radius_m=1_000, where=surveyed).limit(10))
    box_plan = _plan(session, geo.in_bbox_stmt(west=lon, south=lat, east=lon + 0.05, north=lat + 0.05).limit(10))

    assert "idx_geo_probe_location" in radius_plan, radius_plan
    assert "idx_geo_probe_location" in box_plan, box_plan


def test_within_radius_order_matches_the_reported_distance(geo: GeoProbeRepository, session: Session) -> None:
    """Order and distance use one metric (the spheroid), so the list is monotonic even for near ties
    in different directions, where a sphere-based <-> order and the spheroid distance disagree."""
    lon, lat = PLAZA
    ring = [
        {"name": f"r{k}", "quality": "surveyed", "location": f"SRID=4326;POINT({lon + dx} {lat + dy})"}
        for k, (dx, dy) in enumerate(
            (0.03 * math.cos(t / 40 * math.pi) * scale, 0.025 * math.sin(t / 40 * math.pi) * scale)
            for t in range(80)
            for scale in (0.999, 1.0, 1.001)
        )
    ]
    session.execute(insert(GeoProbe), ring)

    distances = [d for _, d in geo.within_radius(lon, lat, radius_m=5_000, limit=1_000)]

    assert len(distances) > 200
    assert distances == sorted(distances)


@pytest.mark.parametrize("radius", [math.nan, math.inf])
def test_within_radius_refuses_a_radius_that_is_not_finite(geo: GeoProbeRepository, radius: float) -> None:
    with pytest.raises(ValueError, match="radius"):
        geo.within_radius(*PLAZA, radius_m=radius, limit=1)


def test_within_radius_refuses_a_point_that_is_not_finite(geo: GeoProbeRepository) -> None:
    with pytest.raises(ValueError, match="longitude"):
        geo.within_radius(math.nan, 0.0, radius_m=10, limit=1)


def test_in_bbox_refuses_a_box_half_the_world_wide(geo: GeoProbeRepository) -> None:
    with pytest.raises(ValueError, match="180"):
        geo.in_bbox(west=-180, south=-10, east=180, north=10, limit=1)


def test_the_statements_compose_without_a_limit(geo: GeoProbeRepository, session: Session) -> None:
    """A slice that groups rows (parts back to features) builds on the statement with no limit."""
    lon, lat = PLAZA
    near = geo.within_radius_stmt(lon, lat, radius_m=2_000).subquery()
    box = geo.in_bbox_stmt(west=lon - 1, south=lat - 1, east=lon + 1, north=lat + 1).subquery()

    assert session.scalar(select(func.count()).select_from(near)) == 3
    assert session.scalar(select(func.count()).select_from(box)) == 4
