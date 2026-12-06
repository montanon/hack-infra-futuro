"""S2 (HIF-61) on real PostGIS, with synthetic shapes only: layers loaded or only catalogued, features of
mixed geometry types in one layer, their natural keys, the parts "features near a point" (Q4) runs on
and the index it uses, and project footprints."""

from typing import Any

import pytest
from sqlalchemy import delete, func, insert, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from sqlmodel import col

from hif_db.models import DataSource, GeoFeature, GeoFeaturePart, GeoLayer, ProjectPart
from hif_db.repositories import GeoFeatureRepository, GeoLayerRepository, ProjectPartRepository
from tests.db.repositories.seed import expediente, project, sha

# Plaza de Armas, Santiago; 0.001 degrees of latitude is about 111 m.
LON, LAT = -70.6506, -33.4378


def ewkt(wkt: str) -> Any:
    """EWKT in SRID 4326; GeoAlchemy2 accepts it for a geometry column."""
    return f"SRID=4326;{wkt}"


def box(lon: float, lat: float, half: float) -> Any:
    w, e, s, n = lon - half, lon + half, lat - half, lat + half
    return ewkt(f"POLYGON(({w} {s},{e} {s},{e} {n},{w} {n},{w} {s}))")


def _source(session: Session) -> DataSource:
    source = DataSource(slug="synthetic-geodata", title="Synthetic layers", kind="file")
    session.add(source)
    session.flush()
    return source


def _layer(session: Session, source: DataSource, slug: str, **fields: Any) -> GeoLayer:
    values: dict[str, Any] = {"slug": slug, "title": slug, "data_source_id": source.id, "loaded": True}
    values.update(fields)
    layer = GeoLayer(**values)
    session.add(layer)
    session.flush()
    return layer


def _feature(session: Session, layer: GeoLayer, ref: str, geom: Any, **fields: Any) -> GeoFeature:
    feature = GeoFeature(geo_layer_id=layer.id, source_ref=ref, geom=geom, content_sha256=sha(ref), **fields)
    session.add(feature)
    session.flush()
    return feature


@pytest.fixture
def source(session: Session) -> DataSource:
    return _source(session)


# ── layers ─────────────────────────────────────────────────────────────────────


def test_a_catalogued_layer_is_held_unloaded_with_where_to_fetch_it(session: Session, source: DataSource) -> None:
    url = "https://example.invalid/arcgis/rest/services/Demo/MapServer/3/query"
    layer = _layer(session, source, "sea-arcgis:Demo:3", loaded=False, query_url=url, requires_token=False)

    stored = GeoLayerRepository(session).one_by_key(slug="sea-arcgis:Demo:3")
    assert (stored.id, stored.loaded, stored.query_url, stored.art11_letters) == (layer.id, False, url, [])


def test_a_layer_neither_loaded_nor_fetchable_is_refused(session: Session, source: DataSource) -> None:
    with pytest.raises(IntegrityError, match="unloaded_has_query_url"):
        _layer(session, source, "nowhere", loaded=False)


def test_a_layer_records_the_fields_its_importer_dropped(session: Session, source: DataSource) -> None:
    _layer(session, source, "mma-snaspe", redacted_fields=["RUT_ADMIN", "TELEFONO"], art11_letters=["d"])

    stored = GeoLayerRepository(session).one_by_key(slug="mma-snaspe")
    assert (stored.redacted_fields, stored.art11_letters) == (["RUT_ADMIN", "TELEFONO"], ["d"])


def test_a_slug_names_one_layer(session: Session, source: DataSource) -> None:
    _layer(session, source, "mma-snaspe")
    with pytest.raises(IntegrityError, match="uq_geo_layer_slug"):
        _layer(session, source, "mma-snaspe")


# ── features ───────────────────────────────────────────────────────────────────


def test_one_layer_holds_points_lines_and_polygons(session: Session, source: DataSource) -> None:
    layer = _layer(session, source, "mixed")
    _feature(session, layer, "p", ewkt(f"POINT({LON} {LAT})"))
    _feature(session, layer, "l", ewkt(f"LINESTRING({LON} {LAT}, {LON + 0.01} {LAT})"))
    _feature(session, layer, "a", box(LON, LAT, 0.01))

    kinds = session.scalars(select(func.GeometryType(col(GeoFeature.geom))).order_by(col(GeoFeature.source_ref)))
    assert list(kinds) == ["POLYGON", "LINESTRING", "POINT"]


def test_a_source_ref_names_one_feature_per_layer(session: Session, source: DataSource) -> None:
    first, second = _layer(session, source, "a"), _layer(session, source, "b")
    _feature(session, first, "1", ewkt(f"POINT({LON} {LAT})"))
    _feature(session, second, "1", ewkt(f"POINT({LON} {LAT})"))  # another layer: allowed
    with pytest.raises(IntegrityError, match="uq_geo_feature_geo_layer_id_source_ref"):
        _feature(session, first, "1", ewkt(f"POINT({LON} {LAT})"))


def test_a_reimported_feature_updates_by_its_natural_key(session: Session, source: DataSource) -> None:
    layer = _layer(session, source, "rivers")
    repo = GeoFeatureRepository(session)
    point = ewkt(f"POINT({LON} {LAT})")
    repo.upsert_many(
        [GeoFeature(geo_layer_id=layer.id, source_ref="r1", name="Mapocho", geom=point, content_sha256=sha(1))]
    )

    result = repo.upsert_many(
        [GeoFeature(geo_layer_id=layer.id, source_ref="r1", name="Río Mapocho", geom=point, content_sha256=sha(2))]
    )

    assert (result.inserted, result.updated) == (0, 1)
    assert repo.one_by_key(geo_layer_id=layer.id, source_ref="r1").name == "Río Mapocho"


# ── parts and "near" (Q4) ──────────────────────────────────────────────────────


def test_a_large_polygon_is_cut_into_parts_and_found_once(session: Session, source: DataSource) -> None:
    layer = _layer(session, source, "park")
    # A circle of 2,000 vertices: ST_Subdivide cuts it into parts of at most 256.
    big = _feature(
        session,
        layer,
        "big",
        session.scalar(select(func.ST_Buffer(func.ST_GeomFromEWKT(ewkt(f"POINT({LON} {LAT})")), 0.05, 500))),
    )
    repo = GeoFeatureRepository(session)

    parts = repo.refresh_parts([big.id])
    found = repo.near([layer.id], LON, LAT, 10, limit=10)

    assert parts > 1
    assert [(n.feature.source_ref, n.distance_m) for n in found] == [("big", 0.0)]  # inside: distance 0


def test_near_is_nearest_first_and_keeps_to_the_asked_layers(session: Session, source: DataSource) -> None:
    rivers, parks = _layer(session, source, "rivers"), _layer(session, source, "parks")
    near = _feature(
        session, rivers, "near", ewkt(f"LINESTRING({LON - 0.01} {LAT + 0.001}, {LON + 0.01} {LAT + 0.001})")
    )
    far = _feature(session, rivers, "far", ewkt(f"POINT({LON} {LAT + 0.004})"))
    out = _feature(session, rivers, "out", ewkt(f"POINT({LON} {LAT + 0.02})"))  # ~2.2 km
    other = _feature(session, parks, "other", box(LON, LAT, 0.01))  # covers the point, another layer
    repo = GeoFeatureRepository(session)
    repo.refresh_parts([near.id, far.id, out.id, other.id])

    found = repo.near([rivers.id], LON, LAT, 1_000, limit=10)

    assert [n.feature.source_ref for n in found] == ["near", "far"]
    assert [round(n.distance_m, -1) for n in found] == [110.0, 440.0]
    assert [n.feature.source_ref for n in repo.near([rivers.id, parks.id], LON, LAT, 1_000, limit=1)] == ["other"]
    assert repo.near([], LON, LAT, 1_000, limit=10) == []


def test_refreshing_parts_replaces_them_and_a_deleted_feature_takes_its_parts(
    session: Session, source: DataSource
) -> None:
    layer = _layer(session, source, "zones")
    feature = _feature(session, layer, "z", box(LON, LAT, 0.01))
    repo = GeoFeatureRepository(session)
    repo.refresh_parts([feature.id])
    repo.refresh_parts([feature.id])

    def parts() -> int:
        return session.scalar(select(func.count()).select_from(GeoFeaturePart)) or 0

    assert parts() == 1
    session.execute(delete(GeoFeature).where(col(GeoFeature.id) == feature.id))
    assert parts() == 0


def test_near_uses_the_layer_and_geography_index(session: Session, source: DataSource) -> None:
    layers = [_layer(session, source, f"grid-{n}") for n in range(3)]
    repo = GeoFeatureRepository(session)
    repo.upsert_many(
        GeoFeature(
            geo_layer_id=layers[(i + j) % 3].id,
            source_ref=f"{i}-{j}",
            geom=ewkt(f"POINT({LON - 1 + i / 30} {LAT - 1 + j / 30})"),
            content_sha256=sha(i, j),
        )
        for i in range(60)
        for j in range(60)
    )
    session.connection().exec_driver_sql("ANALYZE geo_feature_part")
    # The index must be usable for this predicate; forbidding seq scans keeps the test off cost estimates.
    session.connection().exec_driver_sql("SET LOCAL enable_seqscan = off")
    compiled = (
        repo.near_stmt([layers[0].id], LON, LAT, 2_000)
        .limit(10)
        .compile(dialect=session.get_bind().dialect, compile_kwargs={"render_postcompile": True})
    )
    plan = "\n".join(
        row[0] for row in session.connection().exec_driver_sql("EXPLAIN " + str(compiled), compiled.params)
    )

    assert "ix_geo_feature_part_geo_layer_id_geog" in plan, plan


def test_writing_a_feature_keeps_its_parts_in_step(session: Session, source: DataSource) -> None:
    layer = _layer(session, source, "stations")
    repo = GeoFeatureRepository(session)

    def station(lat: float, digest: str) -> GeoFeature:
        return GeoFeature(
            geo_layer_id=layer.id, source_ref="s1", geom=ewkt(f"POINT({LON} {lat})"), content_sha256=digest
        )

    def part_ids() -> list[int]:
        return list(session.scalars(select(col(GeoFeaturePart.id))))

    repo.upsert_many([station(LAT, sha("here"))])
    assert [n.feature.source_ref for n in repo.near([layer.id], LON, LAT, 10, limit=5)] == ["s1"]
    first = part_ids()

    repo.upsert_many([station(LAT, sha("here"))])  # unchanged: its parts are left alone
    assert part_ids() == first

    repo.upsert_many([station(LAT + 0.1, sha("moved"))])  # ~11 km north
    assert repo.near([layer.id], LON, LAT, 10, limit=5) == []
    assert [n.feature.source_ref for n in repo.near([layer.id], LON, LAT + 0.1, 10, limit=5)] == ["s1"]


def test_a_self_intersecting_polygon_still_gets_parts(session: Session, source: DataSource) -> None:
    layer = _layer(session, source, "messy")
    w, e, s, n = LON - 0.01, LON + 0.01, LAT - 0.01, LAT + 0.01
    bow_tie = ewkt(f"POLYGON(({w} {s},{e} {n},{e} {s},{w} {n},{w} {s}))")
    repo = GeoFeatureRepository(session)

    repo.upsert_many([GeoFeature(geo_layer_id=layer.id, source_ref="bt", geom=bow_tie, content_sha256=sha("bt"))])

    assert [n.feature.source_ref for n in repo.near([layer.id], LON - 0.008, LAT, 50, limit=5)] == ["bt"]
    stored = repo.one_by_key(geo_layer_id=layer.id, source_ref="bt")
    assert session.scalar(select(func.ST_IsValid(col(GeoFeature.geom))).where(col(GeoFeature.id) == stored.id)) is False


def test_a_part_cannot_claim_another_layer_than_its_feature(session: Session, source: DataSource) -> None:
    mine, other = _layer(session, source, "mine"), _layer(session, source, "other")
    feature = _feature(session, mine, "f", ewkt(f"POINT({LON} {LAT})"))

    with pytest.raises(IntegrityError, match="fk_geo_feature_part_geo_feature_id_geo_feature"):
        session.execute(
            insert(GeoFeaturePart).values(
                geo_feature_id=feature.id, geo_layer_id=other.id, geog=ewkt(f"POINT({LON} {LAT})")
            )
        )


def test_near_refuses_a_bad_point_radius_or_limit(session: Session) -> None:
    repo = GeoFeatureRepository(session)
    with pytest.raises(ValueError, match="latitude"):
        repo.near([1], LON, 91, 10, limit=1)
    with pytest.raises(ValueError, match="radius_m"):
        repo.near([1], LON, LAT, 0, limit=1)
    with pytest.raises(ValueError, match="limit"):
        repo.near([1], LON, LAT, 10, limit=501)


# ── project footprints ─────────────────────────────────────────────────────────


def test_a_project_part_is_keyed_by_its_source_and_has_a_known_kind(session: Session, source: DataSource) -> None:
    exp = expediente(2147933035, project(session, "seia:2147933035"))
    session.add(exp)
    session.flush()
    repo = ProjectPartRepository(session)

    def part(ref: str, kind: str) -> ProjectPart:
        return ProjectPart(
            expediente_id=exp.id,
            data_source_id=source.id,
            source_ref=ref,
            kind=kind,
            geom=box(LON, LAT, 0.001),
            content_sha256=sha(ref, kind),
        )

    repo.upsert_many([part("obra-1", "work"), part("ai-1", "area_of_influence")])
    again = repo.upsert_many([part("obra-1", "work")])

    assert (again.inserted, again.unchanged) == (0, 1)
    with pytest.raises(IntegrityError, match="ck_project_part_kind"):
        repo.upsert_many([part("x", "pipeline")])
