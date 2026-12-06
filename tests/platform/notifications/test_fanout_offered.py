"""HIF-271: "Te toca" notifications and deadline reminders use the same move filter as the screen.

An actor who has kernel-allowed rows in the target state, but none offered on the case screen
(``GET /api/cases/{id}?actor=`` returns ``enabled == []``), must receive a plain ``state_changed``
notice (never ``action_required`` / "Te toca") and no deadline reminder.
"""

from datetime import UTC, datetime, time, timedelta

from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session
from sqlmodel import col

from hif_db.models import CaseEvent, Expediente, Notification
from platform_api.services import cases
from platform_api.services import seia_fsm_gen as fsm
from platform_api.services.notifications import reminders
from platform_api.services.notifications.labels import event_label
from tests.platform.notifications.test_fanout import World, build_world

A, E, S = fsm.Actor, fsm.Event, fsm.State
NOON_CHILE = time(16, 0, tzinfo=UTC)


def _step_notices(session: Session, case_id: int, step_seq: int) -> dict[int, Notification]:
    step = session.scalars(
        select(CaseEvent).where(col(CaseEvent.case_id) == case_id, col(CaseEvent.seq) == step_seq)
    ).one()
    rows = session.scalars(
        select(Notification).where(col(Notification.case_id) == case_id, col(Notification.case_event_id) == step.id)
    )
    return {n.user_id: n for n in rows}


def _screen_events(client: TestClient, case_id: int, actor: fsm.Actor) -> list[fsm.Event]:
    response = client.get(f"/api/cases/{case_id}", params={"actor": actor.value})
    assert response.status_code == 200, response.text
    return [fsm.Event(m["event"]) for m in response.json()["enabled"]]


def _file_and_admit(
    session: Session,
    filing: fsm.Event,
    *,
    admit_by: str | None = "beto",
) -> tuple[World, int]:
    world = build_world(session, state=S.TO_BE_FILED)
    filing_facts = ("no_art_11_effect",) if filing is E.FILE_DIA else ()
    cases.apply_event(
        session, world.case.id, filing, A.TITULAR, idempotency_key="file", facts=filing_facts, triggered_by="ana"
    )
    admitted = cases.apply_event(session, world.case.id, E.ADMIT, A.SEA, idempotency_key="admit", triggered_by=admit_by)
    return world, admitted.version


def test_actor_with_no_screen_moves_gets_no_te_toca(client: TestClient, session: Session) -> None:
    world, admit_seq = _file_and_admit(session, E.FILE_EIA)

    # The kernel has citizen rows in admitted (request_pac, recursos), yet the EIA screen offers none.
    assert cases.enabled_events(S.ADMITTED, A.CITIZEN)
    assert _screen_events(client, world.case.id, A.CITIZEN) == []

    follower_notice = _step_notices(session, world.case.id, admit_seq)[world.follower.id]
    assert follower_notice.kind == "state_changed"
    assert "Te toca" not in follower_notice.title
    assert "Lo que puedes hacer" not in follower_notice.body


def test_dia_ice_issued_gives_oaeca_and_citizen_no_te_toca(client: TestClient, session: Session) -> None:
    world, _ = _file_and_admit(session, E.FILE_DIA)
    ice = cases.apply_event(session, world.case.id, E.ISSUE_ICE, A.SEA, idempotency_key="ice", triggered_by="beto")

    # visa_ice is EIA-only and recursos have unattainable guards: neither role has moves on screen.
    assert cases.enabled_events(S.ICE_ISSUED, A.OAECA)
    assert cases.enabled_events(S.ICE_ISSUED, A.CITIZEN)
    assert _screen_events(client, world.case.id, A.OAECA) == []
    assert _screen_events(client, world.case.id, A.CITIZEN) == []

    got = _step_notices(session, world.case.id, ice.version)
    for user in (world.agency, world.follower):
        notice = got[user.id]
        assert notice.kind == "state_changed"
        assert "Te toca" not in notice.title
        assert "Lo que puedes hacer" not in notice.body


def test_notification_moves_match_screen_enabled_moves_for_every_role(client: TestClient, session: Session) -> None:
    world, admit_seq = _file_and_admit(session, E.FILE_EIA, admit_by=None)
    got = _step_notices(session, world.case.id, admit_seq)

    members = [
        (world.titular, A.TITULAR),
        (world.evaluator, A.SEA),
        (world.agency, A.OAECA),
        (world.follower, A.CITIZEN),
        (world.sma, A.SMA),
    ]
    for user, actor in members:
        offered = _screen_events(client, world.case.id, actor)
        notice = got[user.id]
        if not offered:
            assert notice.kind == "state_changed", actor
            assert "Te toca" not in notice.title, actor
            continue
        assert notice.kind == "action_required", actor
        assert notice.title.startswith("Te toca:"), actor
        listed = [line for line in notice.body.splitlines() if line.startswith("- ")]
        assert len(listed) == len(offered), (actor, listed, offered)
        for event in offered:
            assert event_label(event) in notice.body, (actor, event)
        unoffered = {e.event for e in cases.enabled_events(S.ADMITTED, actor)} - set(offered)
        for event in unoffered:
            assert event_label(event) not in notice.body, (actor, event)


def test_post_step_derived_facts_decide_the_notices(client: TestClient, session: Session) -> None:
    world, _ = _file_and_admit(session, E.FILE_EIA)
    closed = cases.apply_event(
        session, world.case.id, E.CLOSE_PAC, A.SEA, idempotency_key="close-pac", triggered_by=None
    )

    # Closing the PAC flips pac_open off in the post-step history, so close_pac leaves the offered list too.
    assert E.CLOSE_PAC not in _screen_events(client, world.case.id, A.SEA)
    sea_after_close = _step_notices(session, world.case.id, closed.version)[world.evaluator.id]
    listed = [line for line in sea_after_close.body.splitlines() if line.startswith("- ")]
    assert not any(event_label(E.CLOSE_PAC) in line for line in listed)

    # Advancing to RCA: SEA and OAECA have no screen moves and get state_changed, while titular gets Te toca.
    cases.apply_event(session, world.case.id, E.ISSUE_ICE, A.SEA, idempotency_key="ice", triggered_by="beto")
    rca = cases.apply_event(
        session, world.case.id, E.QUALIFY_FAVOURABLY, A.SEA, idempotency_key="rca", triggered_by=None
    )
    assert _screen_events(client, world.case.id, A.TITULAR) == [E.FILE_RECLAMACION]
    assert _screen_events(client, world.case.id, A.SEA) == []
    assert _screen_events(client, world.case.id, A.OAECA) == []

    got_rca = _step_notices(session, world.case.id, rca.version)
    assert got_rca[world.titular.id].kind == "action_required"
    assert got_rca[world.evaluator.id].kind == "state_changed"
    assert got_rca[world.agency.id].kind == "state_changed"


def test_deadline_reminder_skips_actor_with_no_screen_moves(client: TestClient, session: Session) -> None:
    world, _ = _file_and_admit(session, E.FILE_EIA)
    session.get_one(Expediente, world.case.expediente_id).instrument = "EIA"
    session.flush()
    admit = session.scalars(
        select(CaseEvent).where(col(CaseEvent.case_id) == world.case.id, col(CaseEvent.event) == E.ADMIT.value)
    ).one()
    last = fsm.add_dias_habiles(admit.recorded_at.astimezone(reminders.CHILE).date(), 120)
    day = last - timedelta(days=1)
    while fsm.dias_habiles_between(day, last) < 5:
        day -= timedelta(days=1)

    assert _screen_events(client, world.case.id, A.CITIZEN) == []
    reminders.sweep(session, now=datetime.combine(day, NOON_CHILE))

    due = {
        n.user_id: n
        for n in session.scalars(
            select(Notification).where(
                col(Notification.case_id) == world.case.id, col(Notification.kind) == "deadline_due"
            )
        )
    }
    assert world.follower.id not in due
    assert world.evaluator.id in due
    assert event_label(E.PUBLISH_DIA_LIST) not in due[world.evaluator.id].body
    assert event_label(E.OPEN_PAC) not in due[world.evaluator.id].body
