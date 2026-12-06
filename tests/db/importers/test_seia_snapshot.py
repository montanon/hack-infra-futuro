"""The SEIA snapshot adapter on synthetic rows, over a synthetic territory: every column rule, comuna
matching, rejections, and an unchanged re-run that writes nothing."""

import io
from datetime import date
from decimal import Decimal
from pathlib import Path
from typing import Any

import pytest
from sqlalchemy import select, update
from sqlmodel import col

from hif_db.importers import territory
from hif_db.importers.seia_snapshot import TABLES, SnapshotAdapter
from hif_db.importing import ImportReport, TableCounts, run_import
from hif_db.models import Comuna, Expediente, ExpedienteComuna, Project
from hif_db.repositories import ExpedienteRepository
from hif_db.service import DatabaseService
from tests.db.importers.layers import LAS_CONDES, LOS_ANGELES, PUNTA_ARENAS, SANTIAGO, feature, square, write_layer
from tests.db.importers.snapshot_rows import row, write_csv


@pytest.fixture
def territory_loaded(db: DatabaseService, tmp_path: Path) -> DatabaseService:
    layer = write_layer(tmp_path / "comunas.geojson", SANTIAGO, LAS_CONDES, PUNTA_ARENAS, LOS_ANGELES)
    run_import(db, territory.TerritoryAdapter(layer), territory.TABLES, out=io.StringIO())
    return db


def _load(db: DatabaseService, path: Path) -> ImportReport:
    return run_import(db, SnapshotAdapter(path), TABLES, out=io.StringIO())


def _expediente(db: DatabaseService, seia_id: int) -> Expediente:
    with db.read() as s:
        return ExpedienteRepository(s).one_by_key(seia_id=seia_id)


def test_a_row_becomes_a_project_and_an_expediente(territory_loaded: DatabaseService, tmp_path: Path) -> None:
    report = _load(territory_loaded, write_csv(tmp_path / "s.csv", row(2147933035)))

    assert report.tables["project"] == TableCounts(inserted=1)
    assert report.tables["expediente"] == TableCounts(inserted=1)
    e = _expediente(territory_loaded, 2147933035)
    with territory_loaded.read() as s:
        project = s.scalars(select(Project).where(col(Project.id) == e.project_id)).one()
    assert (project.key, project.name) == ("seia:2147933035", "Proyecto 2147933035")
    assert (e.instrument, e.listing_status, e.titular_name, e.region_label) == (
        "DIA",
        "Aprobado",
        "Empresa de Prueba SpA",
        "RM",
    )
    assert (e.filed_on, e.qualified_on, e.modified_on) == (date(2024, 5, 1), date(2024, 9, 30), date(2024, 10, 1))
    assert (e.investment_usd, e.location_quality, e.comunas_text) == (Decimal("1500000.00"), "surveyed", None)
    assert e.attributes == {"snapshot": {"id_estado": "4", "id_tipologia": "203"}}


def test_the_point_is_stored_where_the_row_says(territory_loaded: DatabaseService, tmp_path: Path) -> None:
    _load(territory_loaded, write_csv(tmp_path / "s.csv", row(1)))

    with territory_loaded.read() as s:
        near = ExpedienteRepository(s).near(-70.651, -33.452, 10, limit=5)
        assert [(e.seia_id, round(d)) for e, d in near] == [(1, 0)]


@pytest.mark.parametrize(
    ("fields", "quality"),
    [
        ({"LON": "-70.99999999999994", "LAT": "-32.99999999999994"}, "placeholder"),
        ({"LON": "-70.00000441099996", "LAT": "-29.00000240399993"}, "placeholder"),
        ({"LON": "-70.0001", "LAT": "-33.0"}, "surveyed"),  # near a whole degree, not at one
        ({"LON": "", "LAT": ""}, "missing"),
    ],
)
def test_location_quality(
    territory_loaded: DatabaseService, tmp_path: Path, fields: dict[str, str], quality: str
) -> None:
    _load(territory_loaded, write_csv(tmp_path / "s.csv", row(1, **fields)))

    e = _expediente(territory_loaded, 1)
    assert e.location_quality == quality
    assert (e.location is None) == (quality == "missing")


# HIF-70's rule over the synthetic outlines: Santiago's square spans -70.70..-70.60, -33.50..-33.40.
@pytest.mark.parametrize(
    ("lon", "lat", "quality"),
    [
        ("-70.651", "-33.452", "surveyed"),  # inside a comuna
        ("-71.5", "-33.45", "surveyed"),  # about 74 km off the outline: the marine buffer
        ("-76.6", "-33.45", "offshore"),  # the corrupted-digit kind, about 550 km out
        ("-70.65", "-29.5", "offshore"),  # far from every outline, on land or not
    ],
)
def test_a_point_off_the_territory_is_graded_offshore(
    territory_loaded: DatabaseService, tmp_path: Path, lon: str, lat: str, quality: str
) -> None:
    _load(territory_loaded, write_csv(tmp_path / "s.csv", row(1, LON=lon, LAT=lat)))

    e = _expediente(territory_loaded, 1)
    assert e.location_quality == quality
    assert e.location is not None  # kept as published, never corrected


def _island(cut: int, lon: float, lat: float, half: float) -> dict[str, Any]:
    island = feature(cut, f"ISLA {cut}", region=5, region_name="VALPARAÍSO", lon=lon, lat=lat)
    island["geometry"]["coordinates"] = square(lon, lat, half)
    return island


# Island outlines far from every other one: an island of Rapa Nui's size, and an islet smaller than the
# simplification tolerance (0.005°), which must not vanish from the buffer test.
@pytest.mark.parametrize(
    ("lon", "lat", "quality"),
    [
        ("-109.35", "-27.12", "surveyed"),  # on the island
        ("-109.45", "-27.2", "surveyed"),  # off its coast, inside the buffer
        ("-80.3", "-26.3", "surveyed"),  # about 20 km off the islet
        ("-107.0", "-27.12", "offshore"),  # about 230 km from the island
    ],
)
def test_island_points_stay_surveyed(db: DatabaseService, tmp_path: Path, lon: str, lat: str, quality: str) -> None:
    layer = write_layer(
        tmp_path / "comunas.geojson", SANTIAGO, _island(5201, -109.35, -27.12, 0.1), _island(5202, -80.1, -26.3, 0.001)
    )
    run_import(db, territory.TerritoryAdapter(layer), territory.TABLES, out=io.StringIO())

    _load(db, write_csv(tmp_path / "s.csv", row(1, LON=lon, LAT=lat)))

    assert _expediente(db, 1).location_quality == quality


def test_nothing_is_offshore_of_a_territory_with_no_outlines(territory_loaded: DatabaseService, tmp_path: Path) -> None:
    with territory_loaded.transaction() as s:
        s.execute(update(Comuna).values(geom=None))

    _load(territory_loaded, write_csv(tmp_path / "s.csv", row(1, LON="-76.6", LAT="-33.45")))

    assert _expediente(territory_loaded, 1).location_quality == "surveyed"


def test_loading_the_outlines_later_regrades_on_the_next_run(territory_loaded: DatabaseService, tmp_path: Path) -> None:
    csv_path = write_csv(tmp_path / "s.csv", row(1, LON="-76.6", LAT="-33.45"))
    with territory_loaded.transaction() as s:
        saved = dict(s.execute(select(col(Comuna.cut), col(Comuna.geom))).all())
        s.execute(update(Comuna).values(geom=None))
    _load(territory_loaded, csv_path)
    with territory_loaded.transaction() as s:
        for cut, geom in saved.items():
            s.execute(update(Comuna).where(col(Comuna.cut) == cut).values(geom=geom))

    report = _load(territory_loaded, csv_path)

    assert report.tables["expediente"] == TableCounts(updated=1)
    assert _expediente(territory_loaded, 1).location_quality == "offshore"


def test_an_unknown_qualification_date_and_no_investment_load_as_null(
    territory_loaded: DatabaseService, tmp_path: Path
) -> None:
    _load(territory_loaded, write_csv(tmp_path / "s.csv", row(1, FECHA_CALIFICACION_ISO="1900-01-01", INVERSION_US="")))

    e = _expediente(territory_loaded, 1)
    assert (e.qualified_on, e.investment_usd) == (None, None)


def test_listed_comunas_are_matched_across_the_country(territory_loaded: DatabaseService, tmp_path: Path) -> None:
    """Names match by name_key whatever their accents or case, and a pre-split label (Los Ángeles was in
    VIII) does not matter: the region is not part of the match."""
    interregional = row(1, REGION="Interregional", COMUNAS="SANTIAGO-Las Condes-Los Angeles-Atlantis")

    report = _load(territory_loaded, write_csv(tmp_path / "s.csv", interregional))

    assert report.tables["expediente_comuna"] == TableCounts(inserted=3, rejected=1)
    e = _expediente(territory_loaded, 1)
    assert (e.region_label, e.comunas_text) == ("Interregional", "Atlantis")  # unresolved names stay as text
    with territory_loaded.read() as s:
        cuts = s.scalars(select(col(ExpedienteComuna.comuna_cut)).order_by(col(ExpedienteComuna.comuna_cut)))
        assert list(cuts) == ["08301", "13101", "13114"]


def test_a_row_that_breaks_a_rule_loads_nothing_and_is_counted(
    territory_loaded: DatabaseService, tmp_path: Path
) -> None:
    rows = [
        row(1),
        row(2, ESTADO_EVALUACION="Aprobada"),
        row(3, VIA_EVALUACION="XYZ"),
        row(4, INVERSION_US="-5"),
        row(5, LON="N/A"),
        row(6, FECHA_PRESENTACION_ISO="2020-13-01"),
        row(2**63),
    ]

    report = _load(territory_loaded, write_csv(tmp_path / "s.csv", *rows))

    assert report.tables["project"] == TableCounts(inserted=1)
    assert report.tables["expediente"] == TableCounts(inserted=1, rejected=6)
    assert report.tables["expediente_comuna"] == TableCounts(inserted=1, rejected=6)


def test_an_unchanged_rerun_writes_nothing(territory_loaded: DatabaseService, tmp_path: Path) -> None:
    path = write_csv(tmp_path / "s.csv", row(1), row(2, COMUNAS="Santiago-Las Condes"), row(3, LON="", LAT=""))
    _load(territory_loaded, path)

    again = _load(territory_loaded, path)

    assert again.totals() == (0, 0, 10, 0)  # 3 projects, 3 expedientes, 4 comuna links


def test_a_changed_row_updates_its_expediente_and_keeps_its_project(
    territory_loaded: DatabaseService, tmp_path: Path
) -> None:
    _load(territory_loaded, write_csv(tmp_path / "a.csv", row(1)))
    first = _expediente(territory_loaded, 1)

    report = _load(territory_loaded, write_csv(tmp_path / "b.csv", row(1, ESTADO_EVALUACION="Revocado")))

    assert report.tables["expediente"] == TableCounts(updated=1)
    again = _expediente(territory_loaded, 1)
    assert (again.listing_status, again.project_id) == ("Revocado", first.project_id)


def test_staff_usernames_never_reach_the_payload(tmp_path: Path) -> None:
    (record,) = SnapshotAdapter(write_csv(tmp_path / "s.csv", row(1))).records()

    assert "USUARIO" not in record.payload
    assert record.redacted_fields == ("USUARIO",)


def test_a_changed_comuna_list_updates_the_expediente_and_drops_the_unlisted_link(
    territory_loaded: DatabaseService, tmp_path: Path
) -> None:
    _load(territory_loaded, write_csv(tmp_path / "a.csv", row(1, COMUNAS="Santiago-Las Condes")))

    report = _load(territory_loaded, write_csv(tmp_path / "b.csv", row(1, COMUNAS="Santiago-Los Angeles")))

    assert report.tables["expediente"] == TableCounts(updated=1)
    with territory_loaded.read() as s:
        cuts = s.scalars(select(col(ExpedienteComuna.comuna_cut)).order_by(col(ExpedienteComuna.comuna_cut)))
        assert list(cuts) == ["08301", "13101"]
