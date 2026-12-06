"""S5 (HIF-64): evaluation facts. Every natural key and CHECK rejects a bad row on real Postgres, each table
takes a valid row, and every observation key in the corpus gold sets fits ``observation``. Synthetic data
only; no names of people, and no SEA observation text."""

import csv
from datetime import date
from pathlib import Path
from typing import Any

import pytest
from sqlalchemy import insert
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from sqlmodel import SQLModel

from hif_db.models import (
    Adenda,
    Document,
    Expediente,
    ExpedientePermit,
    Icsara,
    Observation,
    ObservationAttribution,
    Organization,
    Pas,
    PasGrantor,
    Project,
    Pronouncement,
    PronouncementPas,
)

GOLD = Path(__file__).resolve().parents[3] / ".agents/skills/corpus/seia/gold"


def rejects(session: Session, *rows: SQLModel) -> None:
    savepoint = session.begin_nested()
    session.add_all(rows)
    with pytest.raises(IntegrityError):
        session.flush()
    savepoint.rollback()


@pytest.fixture
def expediente(session: Session) -> Expediente:
    project = Project(key="seia:5", name="Synthetic")
    session.add(project)
    session.flush()
    e = Expediente(project_id=project.id, seia_id=5, name="Synthetic DIA")
    session.add(e)
    session.flush()
    return e


@pytest.fixture
def docs(session: Session, expediente: Expediente) -> list[Document]:
    rows = [Document(expediente_id=expediente.id, source_ref=f"evaluacion/{i}") for i in range(1, 7)]
    session.add_all(rows)
    session.flush()
    return rows


@pytest.fixture
def orgs(session: Session) -> list[Organization]:
    rows = [
        Organization(slug="agency-a", name="Synthetic agency A", kind="agency"),
        Organization(slug="agency-b", name="Synthetic agency B", kind="agency"),
    ]
    session.add_all(rows)
    session.flush()
    return rows


@pytest.fixture
def icsara(session: Session, expediente: Expediente, docs: list[Document]) -> Icsara:
    i = Icsara(expediente_id=expediente.id, document_id=docs[0].id, sequence=1, kind="icsara")
    session.add(i)
    session.flush()
    return i


@pytest.fixture
def pas(session: Session) -> Pas:
    p = Pas(article=140, title="Synthetic permit", kind="environmental")
    session.add(p)
    session.flush()
    return p


def test_icsara_keys_and_checks(session: Session, expediente: Expediente, docs: list[Document], icsara: Icsara) -> None:
    def row(**kw: Any) -> Icsara:
        values: dict[str, Any] = {"expediente_id": expediente.id, "document_id": docs[1].id, "sequence": 2}
        return Icsara(**({"kind": "complementario"} | values | kw))

    rejects(session, row(sequence=1))  # one ICSARA per sequence number in an expediente
    rejects(session, row(document_id=docs[0].id))  # one ICSARA per document
    rejects(session, row(sequence=0))
    rejects(session, row(kind="informal"))
    session.add(row(answer_due_on=date(2024, 6, 3)))
    session.flush()


def _gold_obs_keys() -> list[str]:
    keys: list[str] = []
    for name in ("st5-icsara1.csv", "st5-icsara2.csv", "kimal-icsara1.csv"):
        with (GOLD / name).open(newline="", encoding="utf-8") as f:
            keys += [r["obs_id"] for r in csv.DictReader(f)]
    return keys


def test_every_gold_observation_key_fits(session: Session, icsara: Icsara) -> None:
    keys = _gold_obs_keys()
    assert {"R1-C1-001", "R2-C1-1.1"} <= set(keys)
    rows = []
    for k in keys:
        _, chapter, number = k.split("-", 2)
        rows.append(Observation(icsara_id=icsara.id, obs_key=k, chapter_no=chapter.removeprefix("C"), number=number))
    session.add_all(rows)
    session.flush()


def test_observation_key_is_unique_per_icsara(
    session: Session, expediente: Expediente, docs: list[Document], icsara: Icsara
) -> None:
    session.add(Observation(icsara_id=icsara.id, obs_key="R1-C1-001", chapter_no="1", number="1"))
    session.flush()
    rejects(session, Observation(icsara_id=icsara.id, obs_key="R1-C1-001", chapter_no="1", number="2"))
    second = Icsara(expediente_id=expediente.id, document_id=docs[1].id, sequence=2, kind="icsara")
    session.add(second)
    session.flush()
    session.add(Observation(icsara_id=second.id, obs_key="R1-C1-001", chapter_no="1", number="1"))
    session.flush()


def test_pronouncement_keys_and_checks(
    session: Session, expediente: Expediente, docs: list[Document], orgs: list[Organization]
) -> None:
    def row(**kw: Any) -> Pronouncement:
        values: dict[str, Any] = {
            "expediente_id": expediente.id,
            "document_id": docs[2].id,
            "organization_id": orgs[0].id,
            "subject": "dia",
            "verdict": "conforme",
        }
        return Pronouncement(**(values | kw))

    session.add(row(letter_date=date(2024, 5, 8)))
    session.flush()
    rejects(session, row(organization_id=orgs[1].id))  # one pronouncement per document
    rejects(session, row(document_id=docs[3].id, subject="rca"))
    rejects(session, row(document_id=docs[3].id, verdict="maybe"))


def test_observation_attribution_key(
    session: Session, icsara: Icsara, docs: list[Document], orgs: list[Organization]
) -> None:
    obs = Observation(icsara_id=icsara.id, obs_key="R1-C1-001", chapter_no="1", number="1")
    session.add(obs)
    session.flush()
    session.add_all(
        [
            ObservationAttribution(observation_id=obs.id, organization_id=orgs[0].id, document_id=docs[2].id),
            ObservationAttribution(observation_id=obs.id, organization_id=orgs[1].id),  # joint sources
        ]
    )
    session.flush()
    rejects(session, ObservationAttribution(observation_id=obs.id, organization_id=orgs[0].id))


def test_adenda_answers_one_icsara_and_has_one_document(
    session: Session, expediente: Expediente, docs: list[Document], icsara: Icsara
) -> None:
    session.add(
        Adenda(expediente_id=expediente.id, document_id=docs[4].id, icsara_id=icsara.id, filed_on=date(2024, 7, 1))
    )
    session.flush()
    rejects(session, Adenda(expediente_id=expediente.id, document_id=docs[4].id, icsara_id=icsara.id))
    rejects(session, Adenda(expediente_id=expediente.id, document_id=docs[5].id))  # it answers an ICSARA


def test_pas_checks(session: Session, pas: Pas) -> None:
    savepoint = session.begin_nested()  # Core insert: the ORM refuses a second instance with the same key
    with pytest.raises(IntegrityError):
        session.execute(insert(Pas).values(article=140, title="Same article", kind="mixed"))
    savepoint.rollback()
    rejects(session, Pas(article=0, title="No article", kind="mixed"))
    rejects(session, Pas(article=141, title="Unknown kind", kind="sectoral"))
    session.add(Pas(article=160, title="Synthetic pronouncement permit", kind="pronouncement"))
    session.flush()


def test_pas_grantor_key_treats_open_validity_as_one(session: Session, pas: Pas, orgs: list[Organization]) -> None:
    session.add_all(
        [
            PasGrantor(pas_article=pas.article, organization_id=orgs[0].id),
            PasGrantor(pas_article=pas.article, organization_id=orgs[1].id, inferred=True),  # joint grantors
            PasGrantor(pas_article=pas.article, organization_id=orgs[0].id, valid_from=date(2023, 9, 6)),  # over time
        ]
    )
    session.flush()
    rejects(session, PasGrantor(pas_article=pas.article, organization_id=orgs[0].id))  # NULLS NOT DISTINCT
    rejects(
        session,
        PasGrantor(
            pas_article=pas.article,
            organization_id=orgs[1].id,
            valid_from=date(2024, 1, 1),
            valid_to=date(2024, 1, 1),
        ),
    )
    rejects(session, PasGrantor(pas_article=999, organization_id=orgs[0].id))  # an unknown article


def test_expediente_permit_and_pronouncement_pas_keys(
    session: Session, expediente: Expediente, docs: list[Document], orgs: list[Organization], pas: Pas
) -> None:
    session.add(ExpedientePermit(expediente_id=expediente.id, pas_article=pas.article, document_id=docs[3].id))
    p = Pronouncement(
        expediente_id=expediente.id,
        document_id=docs[2].id,
        organization_id=orgs[0].id,
        subject="adenda",
        verdict="con_observaciones",
    )
    session.add(p)
    session.flush()
    rejects(session, ExpedientePermit(expediente_id=expediente.id, pas_article=pas.article))
    session.add(PronouncementPas(pronouncement_id=p.id, pas_article=pas.article))
    session.flush()
    rejects(session, PronouncementPas(pronouncement_id=p.id, pas_article=pas.article))
