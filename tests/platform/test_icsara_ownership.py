"""HIF-259: titular ICSARA answers and titular case steps require case ownership.

An authenticated titular may write (or read private drafts of) ICSARA answers and take ``titular``
kernel steps only when the case belongs to an organisation they actively belong to.
"""

from collections.abc import Callable
from dataclasses import dataclass

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session
from sqlmodel import col

from hif_db.models import (
    AppUser,
    CaseAssignment,
    Document,
    Expediente,
    Icsara,
    IcsaraAnswer,
    Observation,
    Organization,
    OrganizationMember,
    Project,
    SeiaCase,
)
from platform_api.api.auth import get_authenticator
from platform_api.services import cases
from platform_api.services import seia_fsm_gen as fsm
from platform_api.services.auth import Caller


@dataclass(frozen=True)
class _SignedUser:
    sub: str
    groups: tuple[str, ...]

    def authenticate(self, token: str | None) -> Caller:
        del token
        return Caller(sub=self.sub, username=self.sub, email="", groups=self.groups, scopes=(), mode="cognito")


@dataclass(frozen=True)
class _CaseFixture:
    case: SeiaCase
    icsara: Icsara
    observation: Observation


@dataclass(frozen=True)
class _OwnershipWorld:
    org_owner: Organization
    org_foreign: Organization
    owned: _CaseFixture
    unowned: _CaseFixture
    project: Project


@pytest.fixture
def as_user(client: TestClient) -> Callable[[str, str], TestClient]:
    app = client.app
    assert isinstance(app, FastAPI)

    def _as(sub: str, group: str = "titular") -> TestClient:
        app.dependency_overrides[get_authenticator] = lambda: _SignedUser(sub=sub, groups=(group,))
        return client

    return _as


def _add_member(session: Session, sub: str, *orgs: Organization, active: bool = True) -> AppUser:
    user = AppUser(cognito_sub=sub, email=f"{sub}@example.org", active=active)
    session.add(user)
    session.flush()
    for org in orgs:
        session.add(OrganizationMember(user_id=user.id, organization_id=org.id))
    session.flush()
    return user


def _make_round(
    session: Session,
    project: Project,
    *,
    titular_id: int | None,
    state: fsm.State = fsm.State.AWAITING_ADENDA,
) -> _CaseFixture:
    expediente = Expediente(project_id=project.id, origin="platform", name="Proyecto Propiedad", titular_id=titular_id)
    session.add(expediente)
    session.flush()
    document = Document(expediente_id=expediente.id, source_ref="evaluacion/icsara-1")
    session.add(document)
    session.flush()
    icsara = Icsara(expediente_id=expediente.id, document_id=document.id, sequence=1, kind="icsara")
    session.add(icsara)
    session.flush()
    observation = Observation(icsara_id=icsara.id, obs_key="R1-C1-001", chapter_no="1", number="1")
    session.add(observation)
    session.flush()
    case = cases.open_case(session, expediente_id=expediente.id, mode="live", state=state)
    return _CaseFixture(case=case, icsara=icsara, observation=observation)


@pytest.fixture
def world(session: Session) -> _OwnershipWorld:
    org_owner = Organization(slug="titular-dueno-259", name="Titular Dueño SpA", kind="company")
    org_foreign = Organization(slug="titular-ajeno-259", name="Titular Ajeno SpA", kind="company")
    session.add_all([org_owner, org_foreign])
    session.flush()

    _add_member(session, "sub-owner", org_owner)
    _add_member(session, "sub-foreign", org_foreign)
    _add_member(session, "sub-unaffiliated")
    _add_member(session, "sub-inactive", org_owner, active=False)
    _add_member(session, "sub-multi", org_owner, org_foreign)

    project = Project(key="platform:ownership-259", name="Proyecto Propiedad")
    session.add(project)
    session.flush()

    owned = _make_round(session, project, titular_id=org_owner.id)
    unowned = _make_round(session, project, titular_id=None)
    return _OwnershipWorld(org_owner=org_owner, org_foreign=org_foreign, owned=owned, unowned=unowned, project=project)


def _answer_url(fx: _CaseFixture) -> str:
    return f"/api/cases/{fx.case.id}/icsara/{fx.icsara.id}/answers/{fx.observation.id}"


def _answers_url(fx: _CaseFixture) -> str:
    return f"/api/cases/{fx.case.id}/icsara/{fx.icsara.id}/answers"


def _step_url(case_id: int) -> str:
    return f"/api/cases/{case_id}/events"


def test_owner_titular_saves_and_reads_icsara_answer(
    as_user: Callable[[str, str], TestClient], world: _OwnershipWorld
) -> None:
    owner = as_user("sub-owner", "titular")
    saved = owner.put(_answer_url(world.owned), json={"text": "Se adjunta modelación."})
    assert saved.status_code == 200, saved.text
    assert [a["text"] for a in saved.json()["answers"]] == ["Se adjunta modelación."]

    listed = owner.get(_answers_url(world.owned))
    assert listed.status_code == 200, listed.text
    assert [a["text"] for a in listed.json()["answers"]] == ["Se adjunta modelación."]


def test_foreign_titular_cannot_overwrite_or_read_icsara_answers(
    as_user: Callable[[str, str], TestClient], session: Session, world: _OwnershipWorld
) -> None:
    owner = as_user("sub-owner", "titular")
    assert owner.put(_answer_url(world.owned), json={"text": "Respuesta original."}).status_code == 200

    foreign = as_user("sub-foreign", "titular")
    write_attempt = foreign.put(_answer_url(world.owned), json={"text": "Sobrescrito por tercero."})
    assert write_attempt.status_code == 403
    read_attempt = foreign.get(_answers_url(world.owned))
    assert read_attempt.status_code == 403

    [stored] = session.scalars(select(IcsaraAnswer).where(col(IcsaraAnswer.case_id) == world.owned.case.id))
    assert stored.text == "Respuesta original."
    assert stored.answered_by == "sub-owner"


@pytest.mark.parametrize("sub", ["sub-unaffiliated", "sub-inactive", "sub-unknown"])
def test_unaffiliated_inactive_or_unknown_titular_cannot_save_icsara_answer(
    as_user: Callable[[str, str], TestClient], world: _OwnershipWorld, sub: str
) -> None:
    caller = as_user(sub, "titular")
    assert caller.put(_answer_url(world.owned), json={"text": "Intento sin afiliación."}).status_code == 403


def test_titular_cannot_save_icsara_answer_on_case_without_titular_org(
    as_user: Callable[[str, str], TestClient], world: _OwnershipWorld
) -> None:
    owner = as_user("sub-owner", "titular")
    assert owner.put(_answer_url(world.unowned), json={"text": "Caso sin organización."}).status_code == 403


def test_multi_org_titular_can_save_icsara_answer_on_their_org_case(
    as_user: Callable[[str, str], TestClient], world: _OwnershipWorld
) -> None:
    multi = as_user("sub-multi", "titular")
    response = multi.put(_answer_url(world.owned), json={"text": "Respuesta de titular con varias orgs."})
    assert response.status_code == 200, response.text


def test_owner_titular_takes_titular_case_step(
    as_user: Callable[[str, str], TestClient], world: _OwnershipWorld
) -> None:
    owner = as_user("sub-owner", "titular")
    response = owner.post(
        _step_url(world.owned.case.id),
        json={"event": "file_adenda", "actor": "titular", "idempotency_key": "oa1"},
    )
    assert response.status_code == 200, response.text
    assert response.json()["state"] == fsm.State.ADENDA_REVIEW.value


def test_foreign_titular_cannot_take_titular_case_step(
    as_user: Callable[[str, str], TestClient], session: Session, world: _OwnershipWorld
) -> None:
    foreign = as_user("sub-foreign", "titular")
    response = foreign.post(
        _step_url(world.owned.case.id),
        json={"event": "file_adenda", "actor": "titular", "idempotency_key": "fa1"},
    )
    assert response.status_code == 403
    assert cases.get_case(session, world.owned.case.id).state == fsm.State.AWAITING_ADENDA.value


def test_titular_cannot_take_step_on_unowned_case_or_without_org_membership(
    as_user: Callable[[str, str], TestClient], world: _OwnershipWorld
) -> None:
    owner = as_user("sub-owner", "titular")
    on_unowned = owner.post(
        _step_url(world.unowned.case.id),
        json={"event": "file_adenda", "actor": "titular", "idempotency_key": "ua1"},
    )
    assert on_unowned.status_code == 403

    unaffiliated = as_user("sub-unaffiliated", "titular")
    on_owned = unaffiliated.post(
        _step_url(world.owned.case.id),
        json={"event": "file_adenda", "actor": "titular", "idempotency_key": "uf1"},
    )
    assert on_owned.status_code == 403


def test_titular_assigned_via_case_assignment_can_act_while_foreign_cannot(
    as_user: Callable[[str, str], TestClient], session: Session, world: _OwnershipWorld
) -> None:
    session.add(CaseAssignment(case_id=world.unowned.case.id, organization_id=world.org_owner.id, role="titular"))
    session.flush()

    foreign = as_user("sub-foreign", "titular")
    refused = foreign.post(
        _step_url(world.unowned.case.id),
        json={"event": "file_adenda", "actor": "titular", "idempotency_key": "fx1"},
    )
    assert refused.status_code == 403

    owner = as_user("sub-owner", "titular")
    allowed = owner.post(
        _step_url(world.unowned.case.id),
        json={"event": "file_adenda", "actor": "titular", "idempotency_key": "ox1"},
    )
    assert allowed.status_code == 200, allowed.text


def test_evaluador_takes_sea_step_and_reads_icsara_answers_on_any_case(
    as_user: Callable[[str, str], TestClient], session: Session, world: _OwnershipWorld
) -> None:
    admitted = _make_round(session, world.project, titular_id=world.org_owner.id, state=fsm.State.ADMITTED)
    evaluador = as_user("sub-foreign", "evaluador")

    step = evaluador.post(
        _step_url(admitted.case.id),
        json={"event": "issue_icsara", "actor": "sea", "idempotency_key": "ei1"},
    )
    assert step.status_code == 200, step.text
    assert evaluador.get(_answers_url(world.owned)).status_code == 200


def test_unknown_case_returns_404_for_signed_in_titular(
    as_user: Callable[[str, str], TestClient], world: _OwnershipWorld
) -> None:
    owner = as_user("sub-owner", "titular")
    assert (
        owner.put(
            f"/api/cases/999999999/icsara/{world.owned.icsara.id}/answers/{world.owned.observation.id}",
            json={"text": "x"},
        ).status_code
        == 404
    )
    assert (
        owner.post(
            _step_url(999999999),
            json={"event": "file_adenda", "actor": "titular", "idempotency_key": "mc1"},
        ).status_code
        == 404
    )
