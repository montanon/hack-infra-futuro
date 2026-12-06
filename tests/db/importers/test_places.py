"""Places beyond a comuna's own name: provinces from the INE layer, curated aliases, and how the SEIA
snapshot uses both, with what stays unlinked named in the report. Synthetic rows throughout."""

import io
from pathlib import Path

import pytest
from sqlalchemy import func, select
from sqlmodel import col

from hif_db.importers import comuna_alias, seia_snapshot, territory
from hif_db.importers.__main__ import parse, run
from hif_db.importing import TableCounts, run_import
from hif_db.models import (
    ComunaAlias,
    Expediente,
    ExpedienteComuna,
    ImportRun,
    Provincia,
    SourceRecord,
    SourceRecordEntity,
)
from hif_db.service import DatabaseService
from tests.db.importers.layers import ANGOL, PAIHUANO, SANTIAGO, write_layer
from tests.db.importers.snapshot_rows import row, write_csv

ALIASES = "\n".join(
    [
        "alias_key,comuna_name_key,note",
        "paiguano,paihuano,first note",
        "atlantida,atlantida,no such comuna",
        ",paihuano,no alias",
        "paiguano,paihuano,SEA spelling of Paihuano",  # repeated: the last row wins, counted once
        "",
    ]
)


@pytest.fixture
def places(db: DatabaseService, tmp_path: Path) -> DatabaseService:
    layer = write_layer(tmp_path / "comunas.geojson", SANTIAGO, ANGOL, PAIHUANO)
    run_import(db, territory.TerritoryAdapter(layer), territory.TABLES, out=io.StringIO())
    aliases = tmp_path / "aliases.csv"
    aliases.write_text(ALIASES, encoding="utf-8")
    run_import(db, comuna_alias.ComunaAliasAdapter(aliases), comuna_alias.TABLES, out=io.StringIO())
    return db


def test_the_territory_brings_its_provinces(places: DatabaseService) -> None:
    with places.read() as s:
        found = s.execute(select(col(Provincia.code), col(Provincia.name_key)).order_by(col(Provincia.code))).all()
    assert [tuple(r) for r in found] == [(41, "elqui"), (92, "malleco"), (131, "santiago")]


def test_an_alias_points_at_its_comuna_and_one_without_a_comuna_is_rejected(
    places: DatabaseService, tmp_path: Path
) -> None:
    with places.read() as s:
        assert dict(s.execute(select(col(ComunaAlias.alias_key), col(ComunaAlias.comuna_cut))).all()) == {
            "paiguano": "04105"
        }
    aliases = tmp_path / "again.csv"
    aliases.write_text(ALIASES, encoding="utf-8")

    again = run_import(places, comuna_alias.ComunaAliasAdapter(aliases), comuna_alias.TABLES, out=io.StringIO())

    assert again.tables["comuna_alias"] == TableCounts(unchanged=1, rejected=2)  # no such comuna, no alias
    with places.read() as s:
        assert s.scalars(select(col(ComunaAlias.note))).one() == "SEA spelling of Paihuano"


def test_the_snapshot_links_aliases_leaves_provinces_unlinked_and_names_what_is_left(
    places: DatabaseService, tmp_path: Path
) -> None:
    listing = row(1, REGION="Interregional", COMUNAS="Paiguano-Malleco-Santiago-Atlantida-Malleco")
    out = io.StringIO()

    report = run_import(
        places, seia_snapshot.SnapshotAdapter(write_csv(tmp_path / "s.csv", listing)), seia_snapshot.TABLES, out=out
    )

    # Santiago is a province and a comuna: the comuna wins. Malleco is only a province: not rejected.
    assert report.tables["expediente_comuna"] == TableCounts(inserted=2, rejected=1)
    with places.read() as s:
        cuts = s.scalars(select(col(ExpedienteComuna.comuna_cut)).order_by(col(ExpedienteComuna.comuna_cut)))
        assert list(cuts) == ["04105", "13101"]
        assert s.scalars(select(col(Expediente.comunas_text))).one() == "Malleco-Atlantida-Malleco"
    assert report.notes == [
        "province-level names left unlinked, 2 mentions: malleco (2)",
        "names that matched no comuna or alias, 1 mentions: atlantida (1)",
    ]
    assert "note: province-level names left unlinked, 2 mentions: malleco (2)" in out.getvalue()


def test_the_command_line_records_each_run_and_its_records(db: DatabaseService, tmp_path: Path) -> None:
    layer = write_layer(tmp_path / "comunas.geojson", SANTIAGO, ANGOL)

    assert run(parse(["territory", str(layer)]), db) == 0

    with db.read() as s:
        statuses = s.scalars(select(col(ImportRun.status))).all()
        records = s.scalar(select(func.count()).select_from(SourceRecord))
    assert (list(statuses), records) == (["ok"], 3)  # two comunas and Antártica


def test_the_command_line_records_derived_rows_with_their_records(db: DatabaseService, tmp_path: Path) -> None:
    layer = write_layer(tmp_path / "comunas.geojson", PAIHUANO)
    aliases = tmp_path / "aliases.csv"
    aliases.write_text(ALIASES, encoding="utf-8")
    assert run(parse(["territory", str(layer)]), db) == 0

    assert run(parse(["comuna-alias", str(aliases)]), db) == 0

    with db.read() as s:
        linked = s.execute(
            select(col(SourceRecord.source_ref), col(SourceRecordEntity.entity_key))
            .join(SourceRecordEntity, col(SourceRecordEntity.source_record_id) == col(SourceRecord.id))
            .where(col(SourceRecordEntity.entity_type) == "comuna_alias")
        ).all()
    assert [tuple(r) for r in linked] == [("paiguano", '["paiguano"]')]  # entity keys are JSON arrays
