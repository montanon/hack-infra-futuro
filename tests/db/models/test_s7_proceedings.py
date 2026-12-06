"""S7 (HIF-66): participation, decisions and proceedings. Every natural key and CHECK rejects a bad row on
real Postgres, and each table accepts a valid one. Observers are parties by role and appearance, never
names. Synthetic data only; no names of people."""

from datetime import UTC, date, datetime
from typing import Any

import pytest
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from sqlmodel import SQLModel

from hif_db.models import (
    CitizenObservation,
    Document,
    Expediente,
    Organization,
    ParticipationProcess,
    Party,
    Proceeding,
    ProceedingDocument,
    Project,
    Qualification,
    RcaCommitment,
)


def rejects(session: Session, *rows: SQLModel) -> None:
    savepoint = session.begin_nested()
    session.add_all(rows)
    with pytest.raises(IntegrityError):
        session.flush()
    savepoint.rollback()


@pytest.fixture
def expediente(session: Session) -> Expediente:
    project = Project(key="seia:66", name="Synthetic")
    session.add(project)
    session.flush()
    e = Expediente(project_id=project.id, seia_id=66, name="Synthetic EIA")
    session.add(e)
    session.flush()
    return e


def doc(session: Session, expediente: Expediente, ref: str) -> Document:
    d = Document(expediente_id=expediente.id, source_ref=ref)
    session.add(d)
    session.flush()
    return d


@pytest.fixture
def court(session: Session) -> Organization:
    o = Organization(slug="tribunal-ambiental-2", name="Segundo Tribunal Ambiental", kind="court")
    session.add(o)
    session.flush()
    return o


# participation_process


def test_participation_process_accepts_a_round(session: Session, expediente: Expediente) -> None:
    order = doc(session, expediente, "evaluacion/12")
    session.add(
        ParticipationProcess(
            expediente_id=expediente.id,
            kind="pac",
            opens_on=date(2024, 3, 1),
            closes_on=date(2024, 4, 12),
            ordered_by_document_id=order.id,
        )
    )
    session.add(ParticipationProcess(expediente_id=expediente.id, kind="pac_new_round", round=1))
    session.add(ParticipationProcess(expediente_id=expediente.id, kind="pac_new_round", round=2))
    session.flush()


def test_participation_process_key_treats_no_round_as_one(session: Session, expediente: Expediente) -> None:
    session.add(ParticipationProcess(expediente_id=expediente.id, kind="pac"))
    session.add(ParticipationProcess(expediente_id=expediente.id, kind="pcpi", round=1))
    session.flush()
    rejects(session, ParticipationProcess(expediente_id=expediente.id, kind="pac"))  # NULLS NOT DISTINCT
    rejects(session, ParticipationProcess(expediente_id=expediente.id, kind="pcpi", round=1))


@pytest.mark.parametrize(
    "kw",
    [
        {"kind": "referendum"},
        {"kind": "pac", "round": 0},
        {"kind": "pac", "opens_on": date(2024, 4, 1), "closes_on": date(2024, 3, 1)},
    ],
    ids=["kind", "round", "closes_before_opens"],
)
def test_participation_process_checks(session: Session, expediente: Expediente, kw: dict[str, Any]) -> None:
    rejects(session, ParticipationProcess(expediente_id=expediente.id, **kw))


# citizen_observation


@pytest.fixture
def pac(session: Session, expediente: Expediente) -> ParticipationProcess:
    p = ParticipationProcess(expediente_id=expediente.id, kind="pac")
    session.add(p)
    session.flush()
    return p


def observer(session: Session, expediente: Expediente, ordinal: int) -> Party:
    p = Party(
        expediente_id=expediente.id,
        kind="natural_person",
        role="observante-pac",
        appearance_ref=f"pac/5#{ordinal}",
        label=f"PAC observer {ordinal}, row 5",
    )
    session.add(p)
    session.flush()
    return p


def test_a_compiled_pac_document_holds_several_observers(
    session: Session, expediente: Expediente, pac: ParticipationProcess
) -> None:
    compiled = doc(session, expediente, "pac/5")
    first, second = observer(session, expediente, 1), observer(session, expediente, 2)
    when = datetime(2024, 3, 20, 15, tzinfo=UTC)
    session.add_all(
        CitizenObservation(participation_process_id=pac.id, party_id=p.id, document_id=compiled.id, submitted_at=when)
        for p in (first, second)
    )
    session.flush()
    rejects(session, CitizenObservation(participation_process_id=pac.id, party_id=first.id, document_id=compiled.id))


def test_citizen_observation_names_nobody() -> None:
    columns = set(SQLModel.metadata.tables["citizen_observation"].columns.keys())
    assert not columns & {"name", "observer_name", "rut", "email", "text"}
    assert {"party_id", "document_id", "participation_process_id"} <= columns


def test_citizen_observation_constraint_names_are_the_explicit_ones(session: Session) -> None:
    names = {
        r[0]
        for r in session.connection().exec_driver_sql(
            "SELECT conname FROM pg_constraint WHERE conrelid = 'citizen_observation'::regclass AND contype IN ('u', 'f')"
        )
    }
    assert {"uq_citizen_observation_natural_key", "fk_citizen_observation_participation_process"} <= names


# qualification and rca_commitment


@pytest.fixture
def rca(session: Session, expediente: Expediente) -> Qualification:
    d = doc(session, expediente, "evaluacion/90")
    q = Qualification(
        expediente_id=expediente.id,
        kind="rca",
        document_id=d.id,
        number="Res. Ex. 123/2024",
        issued_on=date(2024, 9, 2),
        notified_on=date(2024, 9, 4),
        published_on=date(2024, 9, 10),
        outcome_stated="favourable_with_conditions",
    )
    session.add(q)
    session.flush()
    return q


def test_qualification_key_and_vocabularies(session: Session, expediente: Expediente, rca: Qualification) -> None:
    e = expediente.id
    rejects(session, Qualification(expediente_id=e, kind="rca", document_id=rca.document_id))
    other = doc(session, expediente, "evaluacion/88")
    rejects(session, Qualification(expediente_id=e, kind="verdict", document_id=other.id))
    rejects(session, Qualification(expediente_id=e, kind="ice", document_id=other.id, outcome_stated="maybe"))
    session.add(Qualification(expediente_id=e, kind="ice", document_id=other.id, outcome_stated="recommends_approval"))
    session.flush()


def test_rca_commitment_key_and_kind(session: Session, rca: Qualification) -> None:
    session.add(RcaCommitment(qualification_id=rca.id, item_ref="9.4.1", kind="condition", summary="Noise monitoring"))
    session.add(RcaCommitment(qualification_id=rca.id, item_ref="9.4.2", kind="monitoring"))
    session.flush()
    rejects(session, RcaCommitment(qualification_id=rca.id, item_ref="9.4.1", kind="voluntary_commitment"))
    rejects(session, RcaCommitment(qualification_id=rca.id, item_ref="9.5", kind="wish"))


# proceeding and proceeding_document


def test_a_proceeding_has_exactly_one_owner(session: Session, expediente: Expediente) -> None:
    rejects(session, Proceeding(source_ref="R-1-2024", kind="tribunal_ambiental"))
    rejects(
        session,
        Proceeding(
            expediente_id=expediente.id,
            project_id=expediente.project_id,
            source_ref="R-1-2024",
            kind="tribunal_ambiental",
        ),
    )
    session.add(Proceeding(project_id=expediente.project_id, source_ref="PERT-1", kind="pertinencia"))
    session.flush()


def test_proceeding_key_per_owner_and_kind(session: Session, expediente: Expediente) -> None:
    e, p = expediente.id, expediente.project_id
    session.add_all(
        [
            Proceeding(expediente_id=e, source_ref="2146311207", kind="reposicion"),
            Proceeding(expediente_id=e, source_ref="2146311207", kind="invalidacion"),  # another kind
            Proceeding(project_id=p, source_ref="2146311207", kind="reposicion"),  # another owner
        ]
    )
    session.flush()
    rejects(session, Proceeding(expediente_id=e, source_ref="2146311207", kind="reposicion"))
    rejects(session, Proceeding(project_id=p, source_ref="2146311207", kind="reposicion"))  # NULLS NOT DISTINCT


@pytest.mark.parametrize(
    "kw",
    [
        {"kind": "appeal_to_heaven"},
        {"kind": "reclamacion", "filed_on": date(2024, 5, 2), "decided_on": date(2024, 5, 1)},
    ],
    ids=["kind", "decided_before_filed"],
)
def test_proceeding_checks(session: Session, expediente: Expediente, kw: dict[str, Any]) -> None:
    rejects(session, Proceeding(expediente_id=expediente.id, source_ref="x", **kw))


def test_a_proceeding_is_not_its_own_parent(session: Session, expediente: Expediente) -> None:
    pr = Proceeding(expediente_id=expediente.id, source_ref="R-271-2020", kind="tribunal_ambiental")
    session.add(pr)
    session.flush()
    savepoint = session.begin_nested()
    pr.parent_proceeding_id = pr.id
    with pytest.raises(IntegrityError):
        session.flush()
    savepoint.rollback()


def test_a_remedy_targets_an_act_and_lists_its_documents(
    session: Session, expediente: Expediente, court: Organization
) -> None:
    refusal = doc(session, expediente, "evaluacion/40")  # the act challenged: a PAC refusal, not the RCA
    filing = doc(session, expediente, "recursos/2146311207/1")
    ruling = doc(session, expediente, "judicial/2024-02-26_Sentencia_R-271-2020")
    parent = Proceeding(expediente_id=expediente.id, source_ref="R-270-2020", kind="tribunal_ambiental")
    session.add(parent)
    session.flush()
    pr = Proceeding(
        expediente_id=expediente.id,
        source_ref="R-271-2020",
        kind="tribunal_ambiental",
        forum_organization_id=court.id,
        challenged_document_id=refusal.id,
        parent_proceeding_id=parent.id,  # accumulated court cases share a parent
        filed_on=date(2020, 11, 3),
        decided_on=date(2024, 2, 26),
        outcome_stated="acoge parcialmente",
        legal_source="Ley 20.600 art. 17 N°6",
    )
    session.add(pr)
    session.flush()
    session.add_all(
        [
            ProceedingDocument(proceeding_id=pr.id, document_id=filing.id, role="filing"),
            ProceedingDocument(proceeding_id=pr.id, document_id=ruling.id, role="ruling"),
        ]
    )
    session.flush()
    rejects(session, ProceedingDocument(proceeding_id=pr.id, document_id=ruling.id, role="notice"))
