"""The territory adapter on a synthetic INE-shaped layer: regions and comunas, Antártica added, and an
unchanged re-run that writes nothing."""

import io
from pathlib import Path

import pytest
from sqlalchemy import func, select
from sqlmodel import col

from hif_db.importers.territory import TABLES, TerritoryAdapter, cut
from hif_db.importing import TableCounts, run_import
from hif_db.models import Comuna, Region
from hif_db.service import DatabaseService
from hif_db.text import name_key
from tests.db.importers.layers import LAS_CONDES, LOS_ANGELES, PUNTA_ARENAS, SANTIAGO, write_layer


@pytest.fixture
def layer(tmp_path: Path) -> Path:
    return write_layer(tmp_path / "comunas.geojson", SANTIAGO, LAS_CONDES, PUNTA_ARENAS, LOS_ANGELES)


def test_regions_and_comunas_load_with_antartica_added(db: DatabaseService, layer: Path) -> None:
    report = run_import(db, TerritoryAdapter(layer), TABLES, out=io.StringIO())

    assert report.tables["region"].inserted == 3
    assert report.tables["comuna"] == TableCounts(inserted=5)  # four in the layer, and Antártica
    with db.read() as s:
        regions = {r.code: (r.roman, r.name) for r in s.scalars(select(Region))}
        assert regions[13] == ("RM", "METROPOLITANA DE SANTIAGO")
        assert regions[8][0] == "VIII"
        comunas = {c.cut: c for c in s.scalars(select(Comuna))}
        assert sorted(comunas) == ["08301", "12101", "12202", "13101", "13114"]
        assert (comunas["08301"].name_key, comunas["08301"].provincia_code) == ("los angeles", 83)
        assert comunas["12202"].geom is None
        assert comunas["12202"].region_code == 12
        assert comunas["13101"].census == {"n_per": 1001, "prom_edad": 37.5}


def test_every_outline_is_stored_as_a_multipolygon(db: DatabaseService, layer: Path) -> None:
    run_import(db, TerritoryAdapter(layer), TABLES, out=io.StringIO())

    with db.read() as s:
        kinds = s.scalars(select(func.ST_GeometryType(col(Comuna.geom))).where(col(Comuna.geom).is_not(None)))
        assert set(kinds) == {"ST_MultiPolygon"}


def test_an_unchanged_rerun_writes_nothing(db: DatabaseService, layer: Path) -> None:
    run_import(db, TerritoryAdapter(layer), TABLES, out=io.StringIO())

    again = run_import(db, TerritoryAdapter(layer), TABLES, out=io.StringIO())

    assert (again.totals()[0], again.totals()[1]) == (0, 0)


def test_a_changed_outline_is_an_update(db: DatabaseService, tmp_path: Path) -> None:
    run_import(db, TerritoryAdapter(write_layer(tmp_path / "a.geojson", SANTIAGO)), TABLES, out=io.StringIO())
    moved = {
        **SANTIAGO,
        "geometry": {"type": "Polygon", "coordinates": [[[-70, -33], [-69, -33], [-69, -32], [-70, -33]]]},
    }

    report = run_import(db, TerritoryAdapter(write_layer(tmp_path / "b.geojson", moved)), TABLES, out=io.StringIO())

    assert report.tables["comuna"].updated == 1


@pytest.mark.parametrize(
    ("raw", "key"),
    [
        ("Los Ángeles", "los angeles"),
        ("ÑUÑOA", "nunoa"),
        ("O'Higgins", "o higgins"),
        ("  Alto  Biobío ", "alto biobio"),
    ],
)
def test_name_key(raw: str, key: str) -> None:
    assert name_key(raw) == key


def test_cut_is_five_digits() -> None:
    assert (cut(1101), cut("13101")) == ("01101", "13101")
