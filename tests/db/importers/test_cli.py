"""The import command line: it registers the source with its attribution, and a dry run writes nothing."""

from pathlib import Path

import pytest
from sqlalchemy import func, select

from hif_db.importers.__main__ import parse, run
from hif_db.models import Comuna, DataSource
from hif_db.service import DatabaseService
from tests.db.importers.layers import SANTIAGO, write_layer


def _count(db: DatabaseService, model: type) -> int:
    with db.read() as s:
        return s.scalar(select(func.count()).select_from(model)) or 0


def test_a_run_registers_its_source_with_the_licence(db: DatabaseService, tmp_path: Path) -> None:
    layer = write_layer(tmp_path / "comunas.geojson", SANTIAGO)

    assert run(parse(["territory", str(layer)]), db) == 0

    with db.read() as s:
        source = s.scalars(select(DataSource)).one()
    assert (source.slug, source.licence) == ("ine-censo-2024", "CC BY-SA 4.0")
    assert _count(db, Comuna) == 2  # Santiago, and Antártica


def test_a_dry_run_writes_nothing(db: DatabaseService, tmp_path: Path) -> None:
    layer = write_layer(tmp_path / "comunas.geojson", SANTIAGO)

    assert run(parse(["territory", str(layer), "--dry-run"]), db) == 0

    assert (_count(db, DataSource), _count(db, Comuna)) == (0, 0)


def test_a_missing_file_is_refused(tmp_path: Path) -> None:
    with pytest.raises(SystemExit):
        parse(["seia-snapshot", str(tmp_path / "absent.csv")])
