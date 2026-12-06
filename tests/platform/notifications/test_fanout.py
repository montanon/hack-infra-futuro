"""HIF-113: each accepted case step tells the case's people, in the step's own transaction (ADR-0028).

The case is an admitted-to-be DIA with a titular, a SEA office, two assigned organisations (an OAECA
that has work in ``admitted``, the SMA that has none) and a follower. The SEA admits it.
"""

from dataclasses import dataclass
from enum import StrEnum
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session
from sqlmodel import col

from hif_db.models import (
    AppUser,
    CaseAssignment,
    CaseFollower,
    Expediente,
    Notification,
    NotificationDelivery,
    Organization,
    OrganizationMember,
    Project,
    SeiaCase,
)
from hif_db.repositories.cases import CaseRepository
from platform_api.services import cases
from platform_api.services import seia_fsm_gen as fsm
from platform_api.services.notifications import labels

A, E, S = fsm.Actor, fsm.Event, fsm.State


@dataclass
class World:
    case: SeiaCase
    titular: AppUser
    evaluator: AppUser
    agency: AppUser
    sma: AppUser
    follower: AppUser


def _org(session: Session, slug: str, kind: str) -> Organization:
    org = Organization(slug=slug, name=slug.title(), kind=kind)
    session.add(org)
    session.flush()
    return org


def _member(session: Session, sub: str, org: Organization | None = None, *, email_opt_out: bool = False) -> AppUser:
    user = AppUser(cognito_sub=sub, email=f"{sub}@example.org", display_name=sub.title(), email_opt_out=email_opt_out)
    session.add(user)
    session.flush()
    if org is not None:
        session.add(OrganizationMember(organization_id=org.id, user_id=user.id))
        session.flush()
    return user


def build_world(session: Session, *, mode: str = "live", follower_opts_out: bool = False) -> World:
    titular, office = _org(session, "eolica-sur", "company"), _org(session, "sea-biobio", "sea_office")
    agency, sma = _org(session, "sag", "agency"), _org(session, "sma", "agency")
    project = Project(key="seia:4242", name="Parque Eólico Sur")
    session.add(project)
    session.flush()
    expediente = Expediente(
        project_id=project.id,
        seia_id=4242,
        name="Parque Eólico Sur",
        titular_id=titular.id,
        evaluating_office_id=office.id,
    )
    session.add(expediente)
    session.flush()
    case = cases.open_case(session, expediente_id=expediente.id, mode=mode, state=S.FILED)
    session.add_all(
        [
            CaseAssignment(case_id=case.id, organization_id=agency.id, role="oaeca"),
            CaseAssignment(case_id=case.id, organization_id=sma.id, role="sma"),
        ]
    )
    world = World(
        case=case,
        titular=_member(session, "ana", titular),
        evaluator=_member(session, "beto", office),
        agency=_member(session, "carla", agency),
        sma=_member(session, "dario", sma),
        follower=_member(session, "elena", email_opt_out=follower_opts_out),
    )
    session.add(CaseFollower(case_id=case.id, user_id=world.follower.id))
    session.flush()
    return world


@pytest.fixture
def world(session: Session) -> World:
    return build_world(session)


def notices(session: Session, case_id: int) -> dict[int, Notification]:
    rows = session.scalars(select(Notification).where(col(Notification.case_id) == case_id))
    return {n.user_id: n for n in rows}


def deliveries(session: Session, case_id: int) -> list[NotificationDelivery]:
    stmt = (
        select(NotificationDelivery)
        .join(Notification, col(Notification.id) == col(NotificationDelivery.notification_id))
        .where(col(Notification.case_id) == case_id)
    )
    return list(session.scalars(stmt))


def admit(session: Session, world: World, *, key: str = "k1", by: str | None = "beto") -> SeiaCase:
    return cases.apply_event(session, world.case.id, E.ADMIT, A.SEA, idempotency_key=key, triggered_by=by)


def test_a_step_tells_each_role_what_to_do_and_everyone_else_what_happened(session: Session, world: World) -> None:
    admit(session, world)

    got = notices(session, world.case.id)
    kinds = {user_id: n.kind for user_id, n in got.items()}
    assert kinds == {
        world.titular.id: "action_required",  # may publish the extract
        world.agency.id: "action_required",  # owes its sectoral report
        world.follower.id: "action_required",  # may ask for citizen participation
        world.sma.id: "state_changed",  # nothing to do in admitted
    }
    agency = got[world.agency.id]
    assert agency.title == "Te toca: Parque Eólico Sur está en «admitido a trámite»"
    assert "emitir el pronunciamiento sectorial" in agency.body
    assert "RSEIA art. 31" in agency.body  # the admission's legal source
    assert "publicar el extracto" not in agency.body  # the titular's move, not the agency's
    sma = got[world.sma.id]
    assert sma.title == "Parque Eólico Sur: admitido a trámite"
    assert "Lo que puedes hacer" not in sma.body
    assert {n.action_url for n in got.values()} == {f"/casos/{world.case.id}"}
    assert all(n.case_event_id is not None for n in got.values())


def test_the_person_who_fired_the_step_is_not_told(session: Session, world: World) -> None:
    admit(session, world, by="beto")

    assert world.evaluator.id not in notices(session, world.case.id)


def test_a_step_with_no_person_behind_it_tells_the_evaluator_too(session: Session, world: World) -> None:
    admit(session, world, by=None)

    assert notices(session, world.case.id)[world.evaluator.id].kind == "action_required"


def test_each_notice_gets_one_pending_email_unless_its_user_opted_out(session: Session) -> None:
    world = build_world(session, follower_opts_out=True)
    admit(session, world)

    got = notices(session, world.case.id)
    queued = {d.notification_id: d for d in deliveries(session, world.case.id)}
    assert set(queued) == {n.id for uid, n in got.items() if uid != world.follower.id}
    assert {(d.channel, d.status, d.attempts) for d in queued.values()} == {("email", "pending", 0)}
    assert world.follower.id in got  # still in the inbox


def test_a_user_in_two_roles_gets_one_notice_with_both_roles_moves(session: Session, world: World) -> None:
    session.add(CaseFollower(case_id=world.case.id, user_id=world.titular.id))
    session.flush()
    admit(session, world)

    body = notices(session, world.case.id)[world.titular.id].body
    assert "publicar el extracto" in body  # as titular
    assert "solicitar participación ciudadana" in body  # as follower (citizen)
    count = session.scalar(
        select(func.count()).where(
            col(Notification.case_id) == world.case.id, col(Notification.user_id) == world.titular.id
        )
    )
    assert count == 1


def test_inactive_users_are_not_told(session: Session, world: World) -> None:
    world.sma.active = False
    session.flush()
    admit(session, world)

    assert world.sma.id not in notices(session, world.case.id)


def test_a_replay_case_tells_no_one(session: Session) -> None:
    world = build_world(session, mode="replay")
    admit(session, world)

    assert notices(session, world.case.id) == {}


def test_a_rejected_step_tells_no_one(session: Session, world: World) -> None:
    with pytest.raises(cases.StepRejectedError):
        cases.apply_event(session, world.case.id, E.ADMIT, A.TITULAR, idempotency_key="k1", triggered_by="ana")

    assert notices(session, world.case.id) == {}


def test_a_retried_key_writes_no_second_notice(session: Session, world: World) -> None:
    admit(session, world, key="k1")
    first = {uid: n.id for uid, n in notices(session, world.case.id).items()}
    admit(session, world, key="k1")

    assert {uid: n.id for uid, n in notices(session, world.case.id).items()} == first
    assert len(deliveries(session, world.case.id)) == len(first)


def test_a_stale_step_keeps_no_notice(monkeypatch: pytest.MonkeyPatch, session: Session, world: World) -> None:
    monkeypatch.setattr(CaseRepository, "compare_and_set", lambda *_, **__: False)

    with pytest.raises(cases.StaleCaseError):
        admit(session, world)

    assert notices(session, world.case.id) == {}


def test_a_notice_written_by_a_step_that_then_fails_is_not_kept(
    monkeypatch: pytest.MonkeyPatch, session: Session, world: World
) -> None:
    """The fan-out runs inside the step's savepoint: if anything after it fails, it goes too."""
    from platform_api.services.notifications import fanout

    real = fanout.on_step

    def then_fail(*args: Any, **kwargs: Any) -> int:
        real(*args, **kwargs)
        raise cases.StaleCaseError("lost the race after writing")

    monkeypatch.setattr(fanout, "on_step", then_fail)
    with pytest.raises(cases.StaleCaseError):
        admit(session, world)

    assert notices(session, world.case.id) == {}
    assert session.get_one(SeiaCase, world.case.id).state == S.FILED


def test_the_route_does_not_tell_the_caller(client: TestClient, session: Session) -> None:
    world = build_world(session)
    dev = _member(session, "dev")
    session.add(CaseFollower(case_id=world.case.id, user_id=dev.id))
    session.flush()

    response = client.post(
        f"/api/cases/{world.case.id}/events", json={"event": "admit", "actor": "sea", "idempotency_key": "k1"}
    )

    assert response.status_code == 200
    got = notices(session, world.case.id)
    assert dev.id not in got
    assert world.follower.id in got


@pytest.mark.parametrize(
    ("table", "enum"), [(labels.STATE, fsm.State), (labels.EVENT, fsm.Event), (labels.ACTOR, fsm.Actor)]
)
def test_every_kernel_value_has_a_spanish_label(table: dict[object, str], enum: type[StrEnum]) -> None:
    assert set(table) == set(enum), "name the new kernel values in notifications/labels.py"
    assert all(label.strip() for label in table.values())
