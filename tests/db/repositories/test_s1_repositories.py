"""The S1 repositories on the real schema: the per-table rules data-models specified, and the queries the
apps need, with their empty and error cases."""

from datetime import UTC, date, datetime

import pytest
from sqlalchemy import func, select, update
from sqlalchemy.orm import Session
from sqlmodel import col

from hif_db.models import (
    Comuna,
    Expediente,
    ExpedienteComuna,
    ImportRun,
    Organization,
    OrganizationAlias,
    Project,
    SourceRecord,
)
from hif_db.repositories import (
    ComunaRepository,
    ExpedienteComunaRepository,
    ExpedienteFilter,
    ExpedienteRepository,
    OrganizationAliasRepository,
    OrganizationRepository,
    ProjectRepository,
    SourceRecordRepository,
)
from hif_db.repository import MAX_BIND_PARAMS, UpsertResult
from tests.db.repositories.seed import expediente, project, seed_run, seed_territory, sha

# ── provenance ──────────────────────────────────────────────────────────────────


def _record(source_id: int, ref: str, payload: str, first: int, last: int) -> SourceRecord:
    return SourceRecord(
        data_source_id=source_id,
        source_ref=ref,
        payload={"v": payload},
        payload_sha256=sha(payload),
        first_run_id=first,
        last_run_id=last,
    )


PAST = datetime(2000, 1, 1, tzinfo=UTC)


def _two_runs(session: Session) -> tuple[int, int, int]:
    """A source and two of its runs: (source id, first run id, second run id)."""
    run1 = seed_run(session)
    run2 = ImportRun(data_source_id=run1.data_source_id, adapter_version="1")
    session.add(run2)
    session.flush()
    return run1.data_source_id, run1.id, run2.id


def test_a_source_record_follows_the_last_run_without_counting_as_updated(session: Session) -> None:
    source, r1, r2 = _two_runs(session)
    records = SourceRecordRepository(session)
    records.upsert_many([_record(source, "a", "same", r1, r1)])
    session.execute(update(SourceRecord).values({col(SourceRecord.updated_at): PAST}))  # now() is fixed per test

    again = records.upsert_many([_record(source, "a", "same", r2, r2)])

    assert again == UpsertResult(inserted=0, updated=0, unchanged=1)
    stored = records.one_by_key(data_source_id=source, source_ref="a")
    assert (stored.first_run_id, stored.last_run_id) == (r1, r2)  # first stays, last follows
    assert stored.updated_at == PAST  # bookkeeping is not a change


def test_a_record_seen_again_is_no_longer_gone(session: Session) -> None:
    source, r1, r2 = _two_runs(session)
    records = SourceRecordRepository(session)
    records.upsert_many([_record(source, "a", "same", r1, r1)])
    marked = {col(SourceRecord.gone_at): PAST, col(SourceRecord.updated_at): PAST}
    session.execute(update(SourceRecord).values(marked))  # a later run missed it

    records.upsert_many([_record(source, "a", "same", r2, r2)])

    stored = records.one_by_key(data_source_id=source, source_ref="a")
    assert (stored.gone_at, stored.updated_at) == (None, PAST)  # seen again: bookkeeping, not a change


def test_a_record_passed_as_gone_stays_gone(session: Session) -> None:
    source, r1, r2 = _two_runs(session)
    records = SourceRecordRepository(session)
    records.upsert_many([_record(source, "a", "old", r1, r1)])
    gone = _record(source, "a", "new", r2, r2)
    gone.gone_at = PAST

    records.upsert_many([gone])

    assert records.one_by_key(data_source_id=source, source_ref="a").gone_at == PAST


def test_the_last_run_moves_for_every_record_of_a_national_sized_batch(session: Session) -> None:
    """More records than an IN list of key pairs could name (two bind parameters a key, at most 65535):
    the bookkeeping update is one statement over two arrays, and no record is left behind."""
    source, r1, r2 = _two_runs(session)
    records = SourceRecordRepository(session)
    refs = [str(n) for n in range(MAX_BIND_PARAMS // 2 + 1)]
    records.upsert_many([_record(source, ref, "same", r1, r1) for ref in refs])

    records.upsert_many([_record(source, ref, "same", r2, r2) for ref in refs])

    moved = select(func.count()).where(col(SourceRecord.last_run_id) == r2)
    assert session.scalar(moved) == len(refs)


def test_a_changed_payload_is_updated_and_keeps_its_first_run(session: Session) -> None:
    source, r1, r2 = _two_runs(session)
    records = SourceRecordRepository(session)
    records.upsert_many([_record(source, "a", "old", r1, r1)])

    result = records.upsert_many([_record(source, "a", "new", r2, r2)])

    assert result == UpsertResult(inserted=0, updated=1, unchanged=0)
    stored = records.one_by_key(data_source_id=source, source_ref="a")
    assert (stored.payload, stored.first_run_id, stored.last_run_id) == ({"v": "new"}, r1, r2)


# ── organisations ───────────────────────────────────────────────────────────────


def test_an_alias_stays_with_its_organisation_on_a_rerun(session: Session) -> None:
    orgs = OrganizationRepository(session)
    orgs.upsert_many(
        [
            Organization(slug="sea-rm", name="SEA RM", kind="sea_office"),
            Organization(slug="sma", name="SMA", kind="agency"),
        ]
    )
    first, other = orgs.one_by_key(slug="sea-rm"), orgs.one_by_key(slug="sma")
    aliases = OrganizationAliasRepository(session)
    aliases.upsert_many([OrganizationAlias(organization_id=first.id, scheme="gold", alias="SEA-13")])

    result = aliases.upsert_many([OrganizationAlias(organization_id=other.id, scheme="gold", alias="SEA-13")])

    assert result == UpsertResult(inserted=0, updated=0, unchanged=1)
    assert aliases.one_by_key(scheme="gold", alias="SEA-13").organization_id == first.id


# ── projects and expedientes ────────────────────────────────────────────────────


def test_a_reimport_never_moves_an_expediente_to_another_project(session: Session) -> None:
    """Projects merge by pointing one at the other (merged_into_id); an expediente's project never
    changes, even when a later import computes a different one."""
    expedientes = ExpedienteRepository(session)
    founding, other = project(session, "seia:1"), project(session, "seia:2")
    expedientes.upsert_many([expediente(1, founding)])

    result = expedientes.upsert_many([expediente(1, other, name="Renamed upstream")])

    assert result == UpsertResult(inserted=0, updated=1, unchanged=0)
    stored = expedientes.one_by_key(seia_id=1)
    assert (stored.name, stored.project_id) == ("Renamed upstream", founding.id)


def test_by_seia_id_finds_nothing_for_an_unknown_id(session: Session) -> None:
    assert ExpedienteRepository(session).by_seia_id(999) is None


@pytest.fixture
def listed(session: Session) -> ExpedienteRepository:
    """Expedientes 1-4 in Santiago (13101), 5 in Las Condes (13114), 6 in Valparaíso (05101); expediente 1
    is in Santiago twice (listed and from its point), which must not duplicate it in a list."""
    seed_territory(session)
    repo = ExpedienteRepository(session)
    p = project(session, "seia:group")
    rows = [
        expediente(1, p, filed_on=date(2024, 5, 1)),
        expediente(2, p, filed_on=date(2023, 1, 1), instrument="EIA", listing_status="En Calificación"),
        expediente(3, p, filed_on=None),
        expediente(4, p, filed_on=date(2025, 2, 1), listing_status="Rechazado"),
        expediente(5, p, filed_on=date(2024, 6, 1)),
        expediente(6, p, filed_on=date(2024, 7, 1)),
    ]
    repo.upsert_many(rows)
    ids = {e.seia_id: e.id for e in session.scalars(select(Expediente))}
    where = {1: "13101", 2: "13101", 3: "13101", 4: "13101", 5: "13114", 6: "05101"}
    links = [ExpedienteComuna(expediente_id=ids[s], comuna_cut=cut, basis="listed") for s, cut in where.items()]
    links.append(ExpedienteComuna(expediente_id=ids[1], comuna_cut="13101", basis="point"))
    ExpedienteComunaRepository(session).upsert_many(links)
    return repo


def _seia_ids(rows: list[Expediente]) -> list[int | None]:
    return [e.seia_id for e in rows]


def test_in_comuna_lists_newest_filing_first_once_each(listed: ExpedienteRepository) -> None:
    assert _seia_ids(listed.in_comuna("13101", limit=10)) == [4, 1, 2, 3]  # unknown filing date last


def test_in_comuna_pages(listed: ExpedienteRepository) -> None:
    assert _seia_ids(listed.in_comuna("13101", limit=2, offset=1)) == [1, 2]


def test_in_region_covers_every_comuna_of_the_region(listed: ExpedienteRepository) -> None:
    assert _seia_ids(listed.in_region(13, limit=10)) == [4, 5, 1, 2, 3]
    assert _seia_ids(listed.in_region(5, limit=10)) == [6]


def test_filters_narrow_the_list(listed: ExpedienteRepository) -> None:
    approved = ExpedienteFilter(listing_statuses=["Aprobado"])
    eia = ExpedienteFilter(instrument="EIA")
    in_2024 = ExpedienteFilter(filed_from=date(2024, 1, 1), filed_to=date(2024, 12, 31))

    assert _seia_ids(listed.in_comuna("13101", where=approved, limit=10)) == [1, 3]
    assert _seia_ids(listed.in_comuna("13101", where=eia, limit=10)) == [2]
    assert _seia_ids(listed.in_region(13, where=in_2024, limit=10)) == [5, 1]


def test_an_empty_comuna_or_region_lists_nothing(listed: ExpedienteRepository) -> None:
    assert listed.in_comuna("99999", limit=10) == []
    assert listed.in_region(1, limit=10) == []


@pytest.mark.parametrize(
    ("where", "message"),
    [
        (ExpedienteFilter(listing_statuses=["Aprobada"]), "listing status"),
        (ExpedienteFilter(instrument="XYZ"), "instrument"),
        (ExpedienteFilter(filed_from=date(2025, 1, 1), filed_to=date(2024, 1, 1)), "filed_from"),
    ],
)
def test_bad_filters_are_refused(listed: ExpedienteRepository, where: ExpedienteFilter, message: str) -> None:
    with pytest.raises(ValueError, match=message):
        listed.in_comuna("13101", where=where, limit=10)


@pytest.mark.parametrize(("limit", "offset", "message"), [(0, 0, "limit"), (501, 0, "limit"), (10, -1, "offset")])
def test_bad_pages_are_refused(listed: ExpedienteRepository, limit: int, offset: int, message: str) -> None:
    with pytest.raises(ValueError, match=message):
        listed.in_region(13, limit=limit, offset=offset)


def test_a_composite_key_table_pages_and_refuses_lookup_by_id(listed: ExpedienteRepository, session: Session) -> None:
    links = ExpedienteComunaRepository(session)

    assert len(links.page(limit=100)) == 7
    with pytest.raises(TypeError, match="composite"):
        links.get_many([1])


# ── territory ───────────────────────────────────────────────────────────────────


def test_a_comuna_is_found_by_its_name_nationally(session: Session) -> None:
    seed_territory(session)
    comunas = ComunaRepository(session)

    found = comunas.by_name_key("valparaiso")

    assert found is not None
    assert found.cut == "05101"
    assert comunas.by_name_key("atlantis") is None


def test_a_point_is_placed_in_the_comuna_that_covers_it(session: Session) -> None:
    seed_territory(session)
    comunas = ComunaRepository(session)

    assert _cut(comunas.containing(-70.65, -33.45)) == "13101"
    assert _cut(comunas.containing(-70.52, -33.38)) == "13114"
    assert comunas.containing(-75.0, -20.0) is None  # the sea


def _cut(comuna: Comuna | None) -> str | None:
    return comuna.cut if comuna is not None else None


def test_a_point_out_of_range_is_refused(session: Session) -> None:
    with pytest.raises(ValueError, match="latitude"):
        ComunaRepository(session).containing(-70.6, -91.0)


# ── near a point ────────────────────────────────────────────────────────────────


def _at(lon: float, lat: float) -> dict[str, object]:
    return {"location": f"SRID=4326;POINT({lon} {lat})", "location_quality": "surveyed"}


def test_expedientes_near_a_point_come_nearest_first_with_distances(session: Session) -> None:
    repo = ExpedienteRepository(session)
    p = project(session, "seia:near")
    repo.upsert_many(
        [
            expediente(1, p, **_at(-70.65, -33.45)),
            expediente(2, p, **_at(-70.65, -33.46), instrument="EIA"),
            expediente(3, p, **_at(-71.62, -33.05)),  # Valparaíso, about 100 km away
            expediente(4, p),  # no location
            expediente(5, p, location="SRID=4326;POINT(-71 -33)", location_quality="placeholder"),
        ]
    )

    near = repo.near(-70.65, -33.45, 5_000, limit=10)
    around_the_placeholder = repo.near(-71.0, -33.0, 5_000, limit=10)
    eia = repo.near(-70.65, -33.45, 5_000, where=ExpedienteFilter(instrument="EIA"), limit=10)

    assert [(e.seia_id, round(d, -1)) for e, d in near] == [(1, 0.0), (2, 1110.0)]
    assert [e.seia_id for e, _ in eia] == [2]
    assert around_the_placeholder == []  # a placeholder point is not a location
    with pytest.raises(ValueError, match="limit"):
        repo.near(-70.65, -33.45, 5_000, limit=501)


def test_a_reimport_never_undoes_a_project_merge(session: Session) -> None:
    projects = ProjectRepository(session)
    survivor, absorbed = project(session, "seia:1"), project(session, "seia:2")
    absorbed.merged_into_id, absorbed.merge_basis = survivor.id, "curated"
    session.flush()

    result = projects.upsert_many([Project(key="seia:2", name="Renamed upstream")])

    assert result == UpsertResult(inserted=0, updated=1, unchanged=0)
    stored = projects.one_by_key(key="seia:2")
    assert (stored.name, stored.merged_into_id, stored.merge_basis) == ("Renamed upstream", survivor.id, "curated")
