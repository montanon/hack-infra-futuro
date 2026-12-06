"""BaseRepository upserts against the real S1 schema: server defaults, key-only tables, tables without a
content hash, NULLS NOT DISTINCT keys and insert-only loading."""

from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session
from sqlmodel import col

from hif_db.models import DataSource, ExpedienteComuna, Holiday, Region
from hif_db.repositories import (
    DataSourceRepository,
    ExpedienteComunaRepository,
    ExpedienteRepository,
    HolidayRepository,
    RegionRepository,
)
from hif_db.repository import UpsertResult
from tests.db.repositories.seed import expediente, project, seed_territory, sha


def test_server_defaults_fill_columns_the_row_leaves_empty(session: Session) -> None:
    """created_at and updated_at are NOT NULL with a server default; the rows carry None for both."""
    result = DataSourceRepository(session).upsert_many([DataSource(slug="s", title="S", kind="file")])

    assert result == UpsertResult(inserted=1, updated=0, unchanged=0)
    stored = session.scalars(select(DataSource)).one()
    assert stored.created_at is not None
    assert stored.updated_at is not None


def test_a_table_of_key_columns_counts_a_rerun_as_unchanged(session: Session) -> None:
    seed_territory(session)
    exp = ExpedienteRepository(session).add(expediente(1, project(session, "seia:1")))
    links = ExpedienteComunaRepository(session)
    exp_id = exp.id
    assert exp_id is not None

    def link() -> ExpedienteComuna:
        return ExpedienteComuna(expediente_id=exp_id, comuna_cut="13101", basis="listed")

    assert links.upsert_many([link()]) == UpsertResult(inserted=1, updated=0, unchanged=0)
    assert links.upsert_many([link()]) == UpsertResult(inserted=0, updated=0, unchanged=1)


def test_a_table_without_a_content_hash_updates_only_what_changed(session: Session) -> None:
    sources = DataSourceRepository(session)
    sources.upsert_many([DataSource(slug="s", title="S", kind="file")])

    assert sources.upsert_many([DataSource(slug="s", title="S", kind="file")]) == UpsertResult(0, 0, 1)
    assert sources.upsert_many([DataSource(slug="s", title="S, renamed", kind="file")]) == UpsertResult(0, 1, 0)
    assert session.scalars(select(col(DataSource.title))).one() == "S, renamed"


def test_a_hashed_row_without_its_hash_is_compared_by_content(session: Session) -> None:
    regions = RegionRepository(session)
    regions.upsert_many([Region(code=13, name="RM", roman="RM")])

    assert regions.upsert_many([Region(code=13, name="RM", roman="RM")]) == UpsertResult(0, 0, 1)
    assert regions.upsert_many([Region(code=13, name="Metropolitana", roman="RM")]) == UpsertResult(0, 1, 0)


def test_updated_at_moves_only_when_the_row_changes(session: Session) -> None:
    regions = RegionRepository(session)
    regions.upsert_many([Region(code=13, name="RM", roman="RM", content_sha256=sha("a"))])
    first = session.scalars(select(col(Region.updated_at))).one()

    regions.upsert_many([Region(code=13, name="RM", roman="RM", content_sha256=sha("a"))])
    session.expire_all()
    assert session.scalars(select(col(Region.updated_at))).one() == first


def test_a_nulls_not_distinct_key_upserts_national_holidays(session: Session) -> None:
    """(day, region_code) with region_code NULL for a national holiday: a re-run must not duplicate it."""
    seed_territory(session)
    holidays = HolidayRepository(session)
    holidays.upsert_many([Holiday(day=date(2026, 9, 18), name="Independencia Nacional", scope="national")])
    result = holidays.upsert_many([Holiday(day=date(2026, 9, 18), name="Fiestas Patrias", scope="national")])

    assert result == UpsertResult(inserted=0, updated=1, unchanged=0)
    assert session.scalars(select(col(Holiday.name))).all() == ["Fiestas Patrias"]


def test_insert_missing_adds_new_keys_and_never_touches_existing_rows(session: Session) -> None:
    """The KMZ adds the expedientes the snapshot lacks; it never overwrites a snapshot row."""
    expedientes = ExpedienteRepository(session)
    p1, p2 = project(session, "seia:1"), project(session, "seia:2")
    expedientes.upsert_many([expediente(1, p1, name="From the snapshot")])

    result = expedientes.insert_missing(
        [expediente(1, p1, name="From the KMZ", listing_status=None), expediente(2, p2, listing_status=None)]
    )

    assert result == UpsertResult(inserted=1, updated=0, unchanged=1)
    assert expedientes.get_by_key(seia_id=1).name == "From the snapshot"  # type: ignore[union-attr]  # present: just upserted
    assert expedientes.get_by_key(seia_id=2) is not None
