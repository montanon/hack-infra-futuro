"""BaseRepository upserts against the real S1 schema: server defaults, key-only tables, tables without a
content hash, NULLS NOT DISTINCT keys and insert-only loading."""

from datetime import UTC, date, datetime

from sqlalchemy import select, update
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

PAST = datetime(2000, 1, 1, tzinfo=UTC)


def test_server_defaults_fill_columns_the_row_leaves_empty(session: Session) -> None:
    """created_at and updated_at are NOT NULL with a server default; the rows carry None for both."""
    result = DataSourceRepository(session).upsert_many([DataSource(slug="s", title="S", kind="file")])

    assert result == UpsertResult(inserted=1, updated=0, unchanged=0)
    stored = session.scalars(select(DataSource)).one()
    assert isinstance(stored.created_at, datetime)
    assert stored.updated_at == stored.created_at


def test_a_table_of_key_columns_counts_a_rerun_as_unchanged(session: Session) -> None:
    seed_territory(session)
    exp = ExpedienteRepository(session).add(expediente(1, project(session, "seia:1")))
    links = ExpedienteComunaRepository(session)

    def link() -> ExpedienteComuna:
        return ExpedienteComuna(expediente_id=exp.id, comuna_cut="13101", basis="listed")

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


def _backdate_regions(session: Session) -> None:
    """now() is fixed for a whole transaction, and each test is one: move updated_at into the past so a
    re-run that sets it again is visible."""
    session.execute(update(Region).values({col(Region.updated_at): PAST}))
    session.expire_all()


def _updated_at(session: Session) -> datetime:
    return session.scalars(select(col(Region.updated_at))).one()


def test_updated_at_stays_when_the_row_is_unchanged(session: Session) -> None:
    regions = RegionRepository(session)
    regions.upsert_many([Region(code=13, name="RM", roman="RM", content_sha256=sha("a"))])
    _backdate_regions(session)

    regions.upsert_many([Region(code=13, name="RM", roman="RM", content_sha256=sha("a"))])

    assert _updated_at(session) == PAST


def test_updated_at_moves_when_the_row_changes(session: Session) -> None:
    regions = RegionRepository(session)
    regions.upsert_many([Region(code=13, name="RM", roman="RM", content_sha256=sha("a"))])
    _backdate_regions(session)

    regions.upsert_many([Region(code=13, name="Metropolitana", roman="RM", content_sha256=sha("b"))])

    assert _updated_at(session) > PAST


def test_a_row_without_a_hash_is_compared_with_a_hashed_one_by_content(session: Session) -> None:
    """A stored row has a hash, the incoming one none: the content decides, not the missing hash."""
    regions = RegionRepository(session)
    regions.upsert_many([Region(code=13, name="RM", roman="RM", content_sha256=sha("a"))])

    same = regions.upsert_many([Region(code=13, name="RM", roman="RM")])
    changed = regions.upsert_many([Region(code=13, name="Metropolitana", roman="RM")])

    assert same == UpsertResult(inserted=0, updated=0, unchanged=1)
    assert changed == UpsertResult(inserted=0, updated=1, unchanged=0)
    stored = regions.one_by_key(code=13)
    assert (stored.name, stored.content_sha256) == ("Metropolitana", None)  # a stale hash is not kept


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
    assert expedientes.one_by_key(seia_id=1).name == "From the snapshot"
    assert expedientes.one_by_key(seia_id=2).name == "Proyecto 2"
