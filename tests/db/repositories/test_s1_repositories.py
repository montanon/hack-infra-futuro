"""The S1 repositories on the real schema: the per-table rules data-models specified, and the queries the
apps need, with their empty and error cases."""

from datetime import date

import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session
from sqlmodel import col

from hif_db.models import Expediente, ExpedienteComuna, Organization, OrganizationAlias, SourceRecord
from hif_db.repositories import (
    ComunaRepository,
    ExpedienteComunaRepository,
    ExpedienteFilter,
    ExpedienteRepository,
    OrganizationAliasRepository,
    OrganizationRepository,
    SourceRecordRepository,
)
from hif_db.repository import UpsertResult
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


def test_a_source_record_follows_the_last_run_without_counting_as_updated(session: Session) -> None:
    run1 = seed_run(session)
    run2 = seed_run(session, slug="other-source")  # a second run row; any run id will do
    records = SourceRecordRepository(session)
    source, r1, r2 = run1.data_source_id, run1.id, run2.id
    assert r1 is not None
    assert r2 is not None
    records.upsert_many([_record(source, "a", "same", r1, r1)])
    before = session.scalars(select(col(SourceRecord.updated_at))).one()

    again = records.upsert_many([_record(source, "a", "same", r2, r2)])

    assert again == UpsertResult(inserted=0, updated=0, unchanged=1)
    session.expire_all()
    stored = session.scalars(select(SourceRecord)).one()
    assert (stored.first_run_id, stored.last_run_id) == (r1, r2)  # first stays, last follows
    assert stored.updated_at == before  # bookkeeping is not a change


def test_a_changed_payload_is_updated_and_keeps_its_first_run(session: Session) -> None:
    run1 = seed_run(session)
    run2 = seed_run(session, slug="other-source")
    records = SourceRecordRepository(session)
    source, r1, r2 = run1.data_source_id, run1.id, run2.id
    assert r1 is not None
    assert r2 is not None
    records.upsert_many([_record(source, "a", "old", r1, r1)])

    result = records.upsert_many([_record(source, "a", "new", r2, r2)])

    assert result == UpsertResult(inserted=0, updated=1, unchanged=0)
    session.expire_all()
    stored = session.scalars(select(SourceRecord)).one()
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
    first = orgs.get_by_key(slug="sea-rm")
    other = orgs.get_by_key(slug="sma")
    assert first is not None
    assert other is not None
    aliases = OrganizationAliasRepository(session)
    assert first.id is not None
    assert other.id is not None
    aliases.upsert_many([OrganizationAlias(organization_id=first.id, scheme="gold", alias="SEA-13")])

    result = aliases.upsert_many([OrganizationAlias(organization_id=other.id, scheme="gold", alias="SEA-13")])

    assert result == UpsertResult(inserted=0, updated=0, unchanged=1)
    assert session.scalars(select(col(OrganizationAlias.organization_id))).one() == first.id


# ── projects and expedientes ────────────────────────────────────────────────────


def test_a_reimport_never_undoes_a_merge(session: Session) -> None:
    expedientes = ExpedienteRepository(session)
    founding, merged_into = project(session, "seia:1"), project(session, "seia:2")
    expedientes.upsert_many([expediente(1, founding)])
    stored = expedientes.by_seia_id(1)
    assert stored is not None
    stored.project_id = merged_into.id  # type: ignore[assignment]  # set: the project was flushed
    session.flush()

    expedientes.upsert_many([expediente(1, founding, name="Renamed upstream")])

    session.expire_all()
    again = expedientes.by_seia_id(1)
    assert again is not None
    assert again.name == "Renamed upstream"
    assert again.project_id == merged_into.id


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
    ids = {e.seia_id: e.id for e in session.scalars(select(Expediente)) if e.id is not None}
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
