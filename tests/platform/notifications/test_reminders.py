"""HIF-122: deadline reminders at 5, 2 and 0 días hábiles before the evaluation plazo's last day.

Every date in these tests comes from the kernel's calendar (``fsm``), as the sweep's own do.
"""

from datetime import UTC, date, datetime, time, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session
from sqlmodel import col

from hif_db.models import CaseEvent, Expediente, Notification, SeiaCase
from platform_api.services import cases
from platform_api.services import seia_fsm_gen as fsm
from platform_api.services.notifications import reminders
from platform_api.services.notifications.worker import HourlySweep
from tests.platform.notifications.test_fanout import World, build_world

A, E, S = fsm.Actor, fsm.Event, fsm.State
NOON_CHILE = time(16, 0, tzinfo=UTC)  # midday in Santiago, so the Chilean day is unambiguous


def step(seq: int, event: fsm.Event, from_state: fsm.State, to_state: fsm.State, day: date) -> CaseEvent:
    return CaseEvent(
        case_id=1,
        seq=seq,
        kind="step",
        event=event.value,
        actor="sea",
        from_state=from_state.value,
        to_state=to_state.value,
        occurred_at=datetime.combine(day, NOON_CHILE),
        kernel_sha256=fsm.KERNEL_SHA256,
        idempotency_key=f"k{seq}",
    )


def test_the_clock_starts_on_admission_and_does_not_run_during_the_adenda() -> None:
    admitted = date(2026, 3, 2)
    icsara = fsm.add_dias_habiles(admitted, 10)
    adenda = fsm.add_dias_habiles(icsara, 15)
    history = [
        step(1, E.ADMIT, S.FILED, S.ADMITTED, admitted),
        step(2, E.ISSUE_ICSARA, S.ADMITTED, S.AWAITING_ADENDA, icsara),
        step(3, E.FILE_ADENDA, S.AWAITING_ADENDA, S.ADENDA_REVIEW, adenda),
    ]

    clock = reminders.evaluation_clock(history)

    assert clock is not None
    assert clock.deadline(60) == fsm.add_dias_habiles(adenda, 50)  # 10 used before the stop, 50 left
    stopped = reminders.evaluation_clock(history[:2])
    assert stopped is not None
    assert stopped.deadline(60) is None


def test_no_clock_before_admission() -> None:
    assert reminders.evaluation_clock([]) is None


def admitted_dia(session: Session) -> tuple[World, date]:
    world = build_world(session, state=S.FILED)
    session.get_one(Expediente, world.case.expediente_id).instrument = "DIA"
    session.flush()
    cases.apply_event(session, world.case.id, E.ADMIT, A.SEA, idempotency_key="admit")
    [admit] = session.scalars(select(CaseEvent).where(col(CaseEvent.case_id) == world.case.id))
    admitted = admit.recorded_at.astimezone(reminders.CHILE).date()
    return world, fsm.add_dias_habiles(admitted, 60)


def day_with(left: int, last: date) -> datetime:
    """The first day from which ``left`` días hábiles remain to ``last``, at Chilean midday."""
    day = last - timedelta(days=1)
    while fsm.dias_habiles_between(day, last) < left:
        day -= timedelta(days=1)
    return datetime.combine(day, NOON_CHILE)


def reminders_of(session: Session, case_id: int) -> list[Notification]:
    stmt = select(Notification).where(col(Notification.case_id) == case_id, col(Notification.kind) == "deadline_due")
    return list(session.scalars(stmt))


def test_five_days_out_the_roles_that_must_act_are_reminded_once(session: Session) -> None:
    world, last = admitted_dia(session)
    now = day_with(5, last)

    assert reminders.sweep(session, now=now) > 0
    assert reminders.sweep(session, now=now) == 0  # a second sweep writes nothing

    got = {n.user_id: n for n in reminders_of(session, world.case.id)}
    assert world.evaluator.id in got  # the SEA has moves in "admitted"
    assert world.titular.id in got
    assert world.sma.id not in got  # no move: nothing to do about this plazo
    notice = got[world.evaluator.id]
    assert notice.title.startswith("Plazo de evaluación: quedan 5 días hábiles")
    assert last.strftime("%d-%m-%Y") in notice.body
    assert "Ley 19.300 art. 18" in notice.body
    assert notice.action_url == f"/casos/{world.case.id}"


def test_only_at_five_two_and_zero_days(session: Session) -> None:
    world, last = admitted_dia(session)

    assert reminders.sweep(session, now=day_with(3, last)) == 0
    assert reminders.sweep(session, now=day_with(2, last)) > 0
    assert reminders.sweep(session, now=datetime.combine(last, NOON_CHILE)) > 0
    titles = {n.title.split(" · ")[0] for n in reminders_of(session, world.case.id)}
    assert titles == {"Plazo de evaluación: quedan 2 días hábiles", "Plazo de evaluación: vence hoy"}
    assert reminders.sweep(session, now=datetime.combine(last + timedelta(days=7), NOON_CHILE)) == 0  # past


def test_a_stopped_clock_writes_no_reminder(session: Session) -> None:
    world, last = admitted_dia(session)
    cases.apply_event(session, world.case.id, E.ISSUE_ICSARA, A.SEA, idempotency_key="icsara")

    for left in reminders.REMIND_AT:
        assert reminders.sweep(session, now=day_with(left, last)) == 0


def test_a_new_step_in_the_plazo_gets_fresh_reminders(session: Session) -> None:
    world, last = admitted_dia(session)
    now = day_with(5, last)
    reminders.sweep(session, now=now)
    before = len(reminders_of(session, world.case.id))

    cases.apply_event(session, world.case.id, E.PUBLISH_RADIO_NOTICES, A.TITULAR, idempotency_key="radio")
    session.refresh(session.get_one(SeiaCase, world.case.id))

    assert reminders.sweep(session, now=now) > 0
    assert len(reminders_of(session, world.case.id)) > before


def test_simulation_cases_get_no_reminders(session: Session) -> None:
    world, last = admitted_dia(session)
    session.get_one(SeiaCase, world.case.id).mode = "simulation"
    session.flush()

    assert reminders.sweep(session, now=day_with(5, last)) == 0


def test_the_sweep_runs_at_most_once_an_hour_and_survives_a_failure() -> None:
    calls: list[float] = []
    now = [0.0]

    def sweep() -> int:
        calls.append(now[0])
        if len(calls) == 1:
            raise RuntimeError("database down")
        return 0

    hourly = HourlySweep(sweep, every=3600, clock=lambda: now[0])
    hourly.maybe_run()  # fails, logged
    now[0] = 1800
    hourly.maybe_run()  # too soon
    now[0] = 3600
    hourly.maybe_run()

    assert calls == [0.0, 3600]
