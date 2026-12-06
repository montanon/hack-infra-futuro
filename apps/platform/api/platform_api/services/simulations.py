"""Start a simulation from any step of a benchmark's real history ("reproducir un caso real").

A fork opens a new ``simulation`` case on its own platform expediente, under the real project and with its
instrument, behind an assumption row (seq 1) that names the replay case and the step it was forked from.
It then takes the replay's steps up to that one through the kernel (``cases.apply_event``), each with its
recorded actor, its row's guards as the facts it needs, and its legal time: replay seq N becomes the fork's
seq N + 1. The case's state is never written by hand (ADR-0018) and the replay case is only read
(``case_event`` is append-only, #105). The service only flushes: the caller's transaction keeps all of it
or, when the kernel refuses a step, none of it.

The participation windows the forked state needs are opened from ``today`` for ``WINDOW_DAYS``, as the
demo seed opens its simulation's: a PAC the fork leaves open, and a new participation round it is in.
"""

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session
from sqlmodel import col

from hif_db.models import CaseEvent, Expediente, ParticipationProcess, SeiaCase
from platform_api.services import cases
from platform_api.services import seia_fsm_gen as fsm
from platform_api.services.notifications.labels import event_label, state_label

REPLAY = "replay"
SIMULATION = "simulation"
WINDOW_DAYS = 30
"""A fork's open windows last 30 calendar days from today, as the seeded simulations' (``SIMULATION_DAYS``)."""

FORK_REASON = "simulación desde el paso {seq} del expediente real #{case_id}"
"""The assumption row's text (its ``legal_source``): the UI reads the step and the replay case from it."""


class ReplayNotFoundError(LookupError):
    """No replay case has this id; the API maps it to 404."""


class StepOutOfRangeError(ValueError):
    """The step is not in the replay's history; the API maps it to 422."""


class ForkRefusedError(Exception):
    """The kernel refuses one of the replay's steps on the fork; the API maps it to 409, and the caller's
    transaction keeps nothing."""

    def __init__(self, seq: int, reason: str, legal_source: str | None) -> None:
        super().__init__(reason)
        self.seq = seq
        self.reason = reason
        self.legal_source = legal_source


@dataclass(frozen=True)
class Fork:
    case: SeiaCase
    replay_case_id: int
    upto_seq: int


def fork(session: Session, replay_case_id: int, upto_seq: int, *, today: date, idempotency_key: str) -> Fork:
    """Open a simulation at the replay's state after step ``upto_seq``, inside the caller's transaction.
    A retry with the same ``idempotency_key`` (a double click) returns the simulation the first opened."""
    replay = _replay(session, replay_case_id)
    history = [e for e in cases.history(session, replay.id) if e.kind == "step"]
    if not any(e.seq == upto_seq for e in history):
        raise StepOutOfRangeError(f"el expediente real #{replay.id} no tiene un paso {upto_seq}")
    key = f"{cases.FORK_KEY_PREFIX}{replay.id}:{upto_seq}:{idempotency_key}"
    if (earlier := cases.opened_once(session, key)) is not None:
        return Fork(case=earlier, replay_case_id=replay.id, upto_seq=upto_seq)
    own = _expediente(session, replay, upto_seq)
    case = cases.open_case(
        session,
        mode=SIMULATION,
        state=fsm.State(history[0].from_state),
        expediente_id=own.id,
        facts=replay.facts,
        assumption=cases.Assumption(
            FORK_REASON.format(seq=upto_seq, case_id=replay.id),
            key,
        ),
    )
    for row in (e for e in history if e.seq <= upto_seq):
        case = _retake(session, case.id, row)
    _windows(session, case, own, today)
    return Fork(case=case, replay_case_id=replay.id, upto_seq=upto_seq)


def _replay(session: Session, case_id: int) -> SeiaCase:
    try:
        case = cases.get_case(session, case_id)
    except cases.CaseNotFoundError as exc:
        raise ReplayNotFoundError(f"no hay un expediente real #{case_id}") from exc
    if case.mode != REPLAY:
        raise ReplayNotFoundError(f"el caso #{case_id} no es un expediente real")
    return case


def _expediente(session: Session, replay: SeiaCase, upto_seq: int) -> Expediente:
    """The fork's own platform expediente, so the real one never holds simulation data."""
    real = None if replay.expediente_id is None else session.get(Expediente, replay.expediente_id)
    if real is None:
        raise ReplayNotFoundError(f"el expediente real #{replay.id} no tiene un expediente del SEIA")
    own = Expediente(
        project_id=real.project_id,
        origin="platform",
        name=f"{real.name} (simulación desde el paso {upto_seq})",
        instrument=real.instrument,
    )
    session.add(own)
    session.flush()
    return own


def _retake(session: Session, case_id: int, row: CaseEvent) -> SeiaCase:
    if row.event is None or row.actor is None:
        raise ForkRefusedError(row.seq, f"El paso {row.seq} del expediente real no es un paso del procedimiento.", None)
    event, actor = fsm.Event(row.event), fsm.Actor(row.actor)
    try:
        return cases.apply_event(
            session,
            case_id,
            event,
            actor,
            idempotency_key=f"fork:{case_id}:{row.seq}",
            facts=row.guards,
            system=actor in cases.SYSTEM_ACTORS,
            occurred_at=row.occurred_at,
        )
    except cases.StepRejectedError as exc:
        state = fsm.State(row.from_state)
        reason = (
            f"No se pudo reproducir el paso {row.seq} del expediente real ({event_label(event)}, "
            f"desde «{state_label(state)}»): el procedimiento no lo permite con lo que registra el expediente."
        )
        raise ForkRefusedError(row.seq, reason, exc.rejection.legal_source) from exc


def _windows(session: Session, case: SeiaCase, own: Expediente, today: date) -> None:
    """Open, from today, the participation windows the forked state leaves open."""
    state = fsm.State(case.state)
    history = cases.history(session, case.id)
    known = cases.guard_facts(history, case.facts, on=today)
    closes = today + timedelta(days=WINDOW_DAYS)
    if "pac_open" in known and _has_rule(state, fsm.Event.CLOSE_PAC):
        _open(session, own.id, "pac", number=None, today=today, closes=closes)
    if state is fsm.State.NEW_PARTICIPATION_ROUND:
        rounds = _count(history, fsm.Event.OPEN_NEW_PARTICIPATION_ROUND)
        _open(session, own.id, "pac_new_round", number=max(rounds, 1), today=today, closes=closes)
    session.flush()


def _open(session: Session, expediente_id: int, kind: str, *, number: int | None, today: date, closes: date) -> None:
    """Open the window from today. Retaking its opening step (``open_pac``, a new round) already recorded it
    on the step's real date (``step_records``, HIF-217), so that row is moved to today rather than added twice."""
    query = select(ParticipationProcess).where(
        col(ParticipationProcess.expediente_id) == expediente_id, col(ParticipationProcess.kind) == kind
    )
    if number is not None:
        query = query.where(col(ParticipationProcess.round) == number)
    window = session.scalars(query).first()
    if window is None:
        window = ParticipationProcess(expediente_id=expediente_id, kind=kind, opens_on=today, closes_on=closes)
        if number is not None:
            window.round = number
        session.add(window)
    else:
        window.opens_on, window.closes_on = today, closes


def _has_rule(state: fsm.State, event: fsm.Event) -> bool:
    return any(row.source is state and row.event is event for row in fsm.TABLE)


def _count(history: Sequence[CaseEvent], event: fsm.Event) -> int:
    return sum(e.kind == "step" and e.event == event.value for e in history)
