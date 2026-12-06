"""Deadline reminders (HIF-122): a sweep, once an hour, that tells the roles who must act how many días
hábiles are left in a case's evaluation plazo, at 5, 2 and 0 días hábiles before its last day.

The plazo is the evaluation period counted from admission: 60 días hábiles for a DIA (Ley 19.300
art. 18), 120 for an EIA (art. 15), suspended while the titular prepares an Adenda or a new
participation round runs (the kernel's ``CLOCK_STOPPED``). Source: corpus ``seia/procedure.md``,
official. Extensions (arts. 16 and 19) are not modelled yet: the reminder uses the base plazo.

Every date sum goes through the kernel's calendar (``fsm.Clock``, ``fsm.dias_habiles_between``), never
Python date arithmetic. The dedup key carries the state's seq (the case's version), so a reminder is
written once per sweep window, and a case that leaves the state gets fresh reminders for the next one.
"""

import logging
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import UTC, date, datetime
from zoneinfo import ZoneInfo

from sqlalchemy import select
from sqlalchemy.orm import Session
from sqlmodel import col

from hif_db.models import CaseEvent, Expediente, SeiaCase
from hif_db.repositories import CaseAudienceQueries, CaseMember
from platform_api.services import seia_fsm_gen as fsm
from platform_api.services.case_facts import guard_facts
from platform_api.services.cases import moves_from
from platform_api.services.notifications.fanout import Action, Notice, project_name, reader_screen, write_notice
from platform_api.services.notifications.labels import event_label, state_label

log = logging.getLogger(__name__)

CHILE = ZoneInfo("America/Santiago")
REMIND_AT = (5, 2, 0)
"""Días hábiles before the plazo's last day at which the roles that must act are reminded."""

PLAZO = {"DIA": 60, "EIA": 120}
"""The evaluation plazo in días hábiles: Ley 19.300 arts. 18 (DIA) and 15 (EIA)."""

LEGAL_SOURCE = {"DIA": "Ley 19.300 art. 18", "EIA": "Ley 19.300 art. 15"}

EVALUATING = frozenset({fsm.State.ADMITTED, fsm.State.ADENDA_REVIEW}) | fsm.CLOCK_STOPPED
"""The states in which the evaluation plazo is running or suspended (admission to the ICE)."""


def evaluation_clock(history: Sequence[CaseEvent]) -> fsm.Clock | None:
    """The case's evaluation clock, replayed from its steps: it starts on admission, stops on entering a
    ``CLOCK_STOPPED`` state and resumes on leaving it. None before admission or without step dates."""
    clock: fsm.Clock | None = None
    for row in history:
        if row.kind != "step" or row.to_state is None:
            continue
        day = _legal_day(row)
        if day is None:
            continue
        target = fsm.State(row.to_state)
        stopped_before = fsm.State(row.from_state) in fsm.CLOCK_STOPPED
        if row.event == fsm.Event.ADMIT.value:
            clock = fsm.Clock.start(day)
            continue
        if clock is None or stopped_before == (target in fsm.CLOCK_STOPPED):
            continue
        clock = clock.resume(day) if stopped_before else clock.stop(day, target)
        if clock is None:  # the kernel refused: the step is dated before the clock's last change
            log.warning("case %s: step %s is dated before the clock's last change; no reminder", row.case_id, row.seq)
            return None
    return clock


def state_entered_seq(history: Sequence[CaseEvent], state: fsm.State) -> int:
    """The seq of the step that brought the case into ``state``: steps that stay in it do not count."""
    entered = 0
    for row in history:
        if row.kind == "step" and row.to_state == state.value and row.from_state != row.to_state:
            entered = row.seq
    return entered


@dataclass(frozen=True)
class Remaining:
    """How many días hábiles are left before the plazo's last day (0 on that day), and that day."""

    days: int
    last_day: date


def remaining(clock: fsm.Clock, plazo: int, today: date) -> Remaining | None:
    """None while the clock is stopped, or once the plazo has passed."""
    last = clock.deadline(plazo)
    if last is None or last < today:
        return None
    return Remaining(fsm.dias_habiles_between(today, last), last)


def _legal_day(row: CaseEvent) -> date | None:
    """The day a step took effect, in Chile: its legal time, else when it was recorded."""
    moment = row.occurred_at or row.recorded_at
    return moment.astimezone(CHILE).date() if moment is not None else None


def sweep(session: Session, *, now: datetime | None = None) -> int:
    """Write the reminders due today for every live case under evaluation; returns how many it wrote."""
    moment = now or datetime.now(UTC)
    today = moment.astimezone(CHILE).date()
    stmt = (
        select(SeiaCase, Expediente)
        .join(Expediente, col(Expediente.id) == col(SeiaCase.expediente_id))
        .where(
            col(SeiaCase.mode) == "live",
            col(SeiaCase.state).in_([s.value for s in EVALUATING]),
            col(Expediente.instrument).in_(list(PLAZO)),
        )
    )
    written = 0
    for case, expediente in session.execute(stmt).all():
        try:
            with session.begin_nested():  # one case's failure rolls back only its own reminders
                written += _remind(session, case, expediente, today, moment)
        except fsm.CalendarRangeError:
            log.warning("case %s: its plazo falls outside the holiday calendar; no reminder", case.id)
        except Exception:  # one bad case must not cost every other case its reminders this hour
            log.exception("case %s: deadline reminder failed", case.id)
    return written


def _remind(session: Session, case: SeiaCase, expediente: Expediente, today: date, now: datetime) -> int:
    history = list(
        session.scalars(select(CaseEvent).where(col(CaseEvent.case_id) == case.id).order_by(col(CaseEvent.seq)))
    )
    clock = evaluation_clock(history)
    instrument = expediente.instrument or ""
    if clock is None or instrument not in PLAZO:
        return 0
    left = remaining(clock, PLAZO[instrument], today)
    threshold = _threshold(left.days) if left is not None else None
    if left is None or threshold is None:
        return 0
    state = fsm.State(case.state)
    known = guard_facts(history, case.facts, on=today)
    moves = moves_from(state, known, history)
    by_user: dict[int, list[CaseMember]] = {}
    for member in CaseAudienceQueries(session).members(case.id):
        by_user.setdefault(member.user_id, []).append(member)
    project = project_name(session, case)
    entered = state_entered_seq(history, state)
    written = 0
    for user_id, roles in by_user.items():
        todo = list(dict.fromkeys(a for m in roles for a in moves(m.role)))
        if not todo:
            continue
        notice = compose(project, state, left, LEGAL_SOURCE[instrument], todo)
        key = f"case:{case.id}:deadline:{state.value}:{entered}:T-{threshold}"
        screen = reader_screen(m.role for m in roles)
        written += write_notice(
            session, user_id, case.id, notice, key, screen=screen, email=not roles[0].email_opt_out, due=now
        )
    return written


def _threshold(days: int) -> int | None:
    """The reminder due with ``days`` left: the nearest of ``REMIND_AT`` at or above it, so a sweep that
    missed the exact day (the worker was down) still sends it once, late, instead of never."""
    due = [t for t in REMIND_AT if t >= days]
    return min(due) if due else None


def compose(project: str, state: fsm.State, left: Remaining, source: str, todo: Sequence[Action]) -> Notice:
    """The reminder's Spanish title and body: the project, the days left, the last day and what to do."""
    when = "vence hoy" if left.days == 0 else f"quedan {left.days} días hábiles"
    last = left.last_day
    steps = "\n".join(f"- {event_label(a.event)} ({a.legal_source})" for a in todo)
    return Notice(
        "deadline_due",
        f"Plazo de evaluación: {when} · {project}",
        f"«{project}» está en «{state_label(state)}». El plazo de evaluación ({source}) "
        f"{when}: su último día es el {last.strftime('%d-%m-%Y')}.\n\nLo que puedes hacer ahora:\n{steps}",
    )
