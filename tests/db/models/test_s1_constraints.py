"""S1 (HIF-60): every natural key and CHECK of the territory, provenance, organisation and project tables
rejects a bad row on real Postgres. Fixtures are synthetic; no names of people (design §4)."""

from datetime import date
from typing import Any

import pytest
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from sqlmodel import SQLModel, col

from hif_db.models import (
    Comuna,
    DataSource,
    Expediente,
    ExpedienteComuna,
    ExpedienteLink,
    Holiday,
    ImportRun,
    Organization,
    OrganizationAlias,
    Project,
    Region,
    SourceRecord,
    SourceRecordEntity,
    Typology,
)

LARGEST_SEEN_SEIA_ID = 2_170_179_278  # above the int4 maximum (2,147,483,647): ids are BIGINT


def rejects(session: Session, *rows: SQLModel) -> None:
    """The rows violate a constraint: the flush fails, and the savepoint keeps the test's transaction usable."""
    savepoint = session.begin_nested()
    session.add_all(rows)
    with pytest.raises(IntegrityError):
        session.flush()
    savepoint.rollback()


@pytest.fixture
def project(session: Session) -> Project:
    p = Project(key="seia:900001", name="Synthetic project")
    session.add(p)
    session.flush()
    return p


@pytest.fixture
def region(session: Session) -> Region:
    r = Region(code=13, name="Metropolitana de Santiago", roman="RM")
    session.add(r)
    session.flush()
    return r


def expediente(project: Project, **kw: Any) -> Expediente:
    values: dict[str, Any] = {"project_id": project.id, "seia_id": 1001, "name": "Synthetic DIA"} | kw
    return Expediente(**values)  # table models skip validation, as rows built by an importer do


def test_a_seia_id_above_int4_round_trips(session: Session, project: Project) -> None:
    session.add(expediente(project, seia_id=LARGEST_SEEN_SEIA_ID))
    session.flush()
    stored = session.scalar(select(col(Expediente.seia_id)).where(col(Expediente.seia_id) == LARGEST_SEEN_SEIA_ID))
    assert stored == LARGEST_SEEN_SEIA_ID


def test_one_expediente_per_seia_id(session: Session, project: Project) -> None:
    session.add(expediente(project))
    session.flush()
    rejects(session, expediente(project, name="Same id again"))


def test_platform_drafts_have_no_seia_id_and_several_may_exist(session: Session, project: Project) -> None:
    session.add_all(
        [expediente(project, seia_id=None, origin="platform"), expediente(project, seia_id=None, origin="platform")]
    )
    session.flush()


@pytest.mark.parametrize(
    "kw",
    [
        {"seia_id": None},  # an e-SEIA expediente must carry its id
        {"origin": "platform"},  # a platform draft must not
        {"seia_id": 0},
        {"instrument": "PDA"},
        {"listing_status": "Rechazado o desistido"},  # never an inferred status word
        {"location_quality": "surveyed"},  # surveyed but no point
        {"location": "SRID=4326;POINT(-70.6 -33.4)"},  # a point but quality says missing
        {"investment_usd": -1},
    ],
    ids=[
        "seia-no-id",
        "platform-with-id",
        "zero-id",
        "instrument",
        "status",
        "quality-no-point",
        "point-missing",
        "investment",
    ],
)
def test_expediente_checks(session: Session, project: Project, kw: dict[str, Any]) -> None:
    rejects(session, expediente(project, **kw))


def test_every_e_seia_status_is_accepted(session: Session, project: Project) -> None:
    from hif_db.models.project import LISTING_STATUSES

    session.add_all(expediente(project, seia_id=2000 + i, listing_status=s) for i, s in enumerate(LISTING_STATUSES))
    session.flush()


def test_an_expediente_link_cannot_point_to_itself(session: Session, project: Project) -> None:
    e = expediente(project)
    session.add(e)
    session.flush()
    assert e.id is not None
    rejects(session, ExpedienteLink(from_expediente_id=e.id, to_expediente_id=e.id, kind="modification_of"))


def test_comuna_codes_are_five_digits_and_names_unique_nationally(session: Session, region: Region) -> None:
    rejects(session, Comuna(cut="1310X", region_code=13, name="X", name_key="x"))
    rejects(session, Comuna(cut="1310", region_code=13, name="X", name_key="x"))
    session.add(Comuna(cut="13101", region_code=13, name="Santiago", name_key="santiago"))
    session.flush()
    rejects(session, Comuna(cut="13199", region_code=13, name="SANTIAGO", name_key="santiago"))
    session.add(Region(code=5, name="Valparaíso", roman="V"))
    session.flush()
    rejects(session, Comuna(cut="05199", region_code=5, name="Santiago", name_key="santiago"))  # another region


def test_a_comuna_can_exist_without_geometry(session: Session, region: Region) -> None:
    session.add(Comuna(cut="13102", region_code=13, name="Cerrillos", name_key="cerrillos"))
    session.flush()


def test_region_codes_are_1_to_16(session: Session) -> None:
    rejects(session, Region(code=17, name="Nowhere", roman="XVII"))


def test_one_national_holiday_per_day(session: Session, region: Region) -> None:
    day = date(2026, 9, 18)
    session.add(Holiday(day=day, name="Independencia", scope="national"))
    session.flush()
    rejects(session, Holiday(day=day, name="Again", scope="national"))  # NULLS NOT DISTINCT
    session.add(Holiday(day=day, name="Regional", scope="regional", region_code=13))
    session.flush()
    rejects(session, Holiday(day=date(2026, 6, 7), name="Mismatch", scope="national", region_code=13))


def test_expediente_comuna_is_unique_per_basis(session: Session, project: Project, region: Region) -> None:
    session.add(Comuna(cut="13101", region_code=13, name="Santiago", name_key="santiago"))
    e = expediente(project)
    session.add(e)
    session.flush()
    assert e.id is not None
    session.add_all(
        [
            ExpedienteComuna(expediente_id=e.id, comuna_cut="13101", basis="listed"),
            ExpedienteComuna(expediente_id=e.id, comuna_cut="13101", basis="point"),
        ]
    )
    session.flush()
    rejects(session, ExpedienteComuna(expediente_id=e.id, comuna_cut="13101", basis="guessed"))


def test_organization_keys_and_rut(session: Session) -> None:
    session.add(Organization(slug="dga-rm", name="DGA, Región Metropolitana", kind="agency"))
    session.flush()
    rejects(session, Organization(slug="dga-rm", name="Duplicate", kind="agency"))
    rejects(session, Organization(slug="x", name="X", kind="person"))
    for bad in ("761234567", "76123456-k", "123456-7"):  # no dash, lower-case K, six digits
        rejects(session, Organization(slug=f"bad-{bad}", name="Y", kind="company", rut=bad))
    session.add(Organization(slug="ok", name="OK", kind="company", rut="76123456-K"))
    session.flush()


def test_one_alias_per_scheme(session: Session) -> None:
    org = Organization(slug="seremi-ma-rm", name="SEREMI Medio Ambiente RM", kind="agency")
    session.add(org)
    session.flush()
    assert org.id is not None
    session.add(OrganizationAlias(organization_id=org.id, scheme="gold-st5", alias="seremi_ma"))
    session.flush()
    rejects(session, OrganizationAlias(organization_id=org.id, scheme="gold-st5", alias="seremi_ma"))


def test_source_record_key_and_hash(session: Session) -> None:
    src = DataSource(slug="synthetic", title="Synthetic", kind="file")
    session.add(src)
    session.flush()
    assert src.id is not None
    run = ImportRun(data_source_id=src.id, adapter_version="1")
    session.add(run)
    session.flush()
    assert run.id is not None

    source_id, run_id = src.id, run.id

    def record(ref: str, sha: str) -> SourceRecord:
        return SourceRecord(
            data_source_id=source_id,
            source_ref=ref,
            payload={"a": 1},
            payload_sha256=sha,
            first_run_id=run_id,
            last_run_id=run_id,
        )

    session.add(record("r1", "a" * 64))
    session.flush()
    rejects(session, record("r1", "b" * 64))
    rejects(session, record("r2", "not-a-hash"))
    rejects(session, ImportRun(data_source_id=src.id, adapter_version="1", status="done"))
    rejects(session, ImportRun(data_source_id=src.id, adapter_version="1", inserted=-1))


def test_typology_is_unique_per_regulation(session: Session) -> None:
    session.add_all(
        [
            Typology(code="ñ.3", regulation="DS40-2012", title="Flammable storage"),
            Typology(code="ñ.3", regulation="DS17-2025", title="Flammable storage, 1,000 t"),
        ]
    )
    session.flush()
    rejects(session, Typology(code="ñ.3", regulation="DS40-2012", title="Again"))


def test_project_key_is_unique_and_typed(session: Session) -> None:
    session.add(Project(key="seia:42", name="A"))
    session.flush()
    rejects(session, Project(key="seia:42", name="Same founder"))
    rejects(session, Project(key="42", name="No scheme"))
    session.add(Project(key="pertinencia:PERTI-2024-123", name="Pertinencia with no expediente"))
    session.flush()


def test_data_source_slug_and_kind(session: Session) -> None:
    session.add(DataSource(slug="snap", title="Snapshot", kind="file"))
    session.flush()
    rejects(session, DataSource(slug="snap", title="Again", kind="file"))
    rejects(session, DataSource(slug="other", title="Other", kind="rumour"))


def test_region_roman_is_unique(session: Session, region: Region) -> None:
    rejects(session, Region(code=5, name="Valparaíso", roman="RM"))


def test_holiday_scope_vocabulary(session: Session) -> None:
    rejects(session, Holiday(day=date(2026, 1, 1), name="X", scope="local"))


def test_import_run_counts_are_non_negative(session: Session) -> None:
    src = DataSource(slug="counts", title="Counts", kind="file")
    session.add(src)
    session.flush()
    assert src.id is not None
    for field in ("inserted", "updated", "unchanged", "rejected"):
        rejects(session, ImportRun.model_validate({"data_source_id": src.id, "adapter_version": "1", field: -1}))


def test_source_record_entity_key(session: Session) -> None:
    src = DataSource(slug="ent", title="Ent", kind="file")
    session.add(src)
    session.flush()
    assert src.id is not None
    run = ImportRun(data_source_id=src.id, adapter_version="1")
    session.add(run)
    session.flush()
    assert run.id is not None
    rec = SourceRecord(
        data_source_id=src.id,
        source_ref="r",
        payload={},
        payload_sha256="c" * 64,
        first_run_id=run.id,
        last_run_id=run.id,
    )
    session.add(rec)
    session.flush()
    assert rec.id is not None
    session.add(SourceRecordEntity(source_record_id=rec.id, entity_type="comuna", entity_key="13101"))
    session.flush()
    rejects(session, SourceRecordEntity(source_record_id=rec.id, entity_type="comuna", entity_key="13101"))


def test_expediente_link_key_and_kind(session: Session, project: Project) -> None:
    a, b = expediente(project, seia_id=1), expediente(project, seia_id=2)
    session.add_all([a, b])
    session.flush()
    assert a.id is not None
    assert b.id is not None
    session.add(ExpedienteLink(from_expediente_id=a.id, to_expediente_id=b.id, kind="modification_of"))
    session.flush()
    rejects(session, ExpedienteLink(from_expediente_id=a.id, to_expediente_id=b.id, kind="modification_of"))
    rejects(session, ExpedienteLink(from_expediente_id=b.id, to_expediente_id=a.id, kind="same_as"))


def test_typology_validity_window(session: Session) -> None:
    rejects(
        session,
        Typology(code="b.1", regulation="DS40-2012", title="X", valid_from=date(2020, 1, 1), valid_to=date(2019, 1, 1)),
    )


def test_a_merge_is_one_hop_with_a_reason(session: Session) -> None:
    survivor = Project(key="seia:100", name="Survivor")
    absorbed = Project(key="draft:5f0c", name="Platform draft")
    session.add_all([survivor, absorbed])
    session.flush()
    savepoint = session.begin_nested()
    absorbed.merged_into_id = survivor.id  # no reason
    with pytest.raises(IntegrityError):
        session.flush()
    savepoint.rollback()
    savepoint = session.begin_nested()
    absorbed.merged_into_id, absorbed.merge_basis = absorbed.id, "curated"  # into itself
    with pytest.raises(IntegrityError):
        session.flush()
    savepoint.rollback()
    rejects(session, Project(key="seia:101", name="X", merged_into_id=survivor.id, merge_basis="vibes"))
    session.add(Project(key="seia:102", name="Filed draft", merged_into_id=survivor.id, merge_basis="filed_as"))
    session.flush()


def test_a_draft_links_to_the_expediente_it_became(session: Session, project: Project) -> None:
    draft = expediente(project, seia_id=None, origin="platform")
    filed = expediente(project, seia_id=555)
    session.add_all([draft, filed])
    session.flush()
    assert draft.id is not None
    assert filed.id is not None
    session.add(ExpedienteLink(from_expediente_id=draft.id, to_expediente_id=filed.id, kind="filed_as"))
    session.flush()
