"""The case service: the only code that changes a case's state, and only through the generated kernel
(ADR-0018). Its protocol is the one HIF-96 model-checks (``specs/case_writer``):

1. read the case (state, version) and take the kernel step on its facts plus the request's;
2. in a savepoint, append the event with ``seq = version + 1``, then compare-and-set the case on the
   version read; if another writer moved it first, nothing is kept and the caller gets a conflict;
3. an idempotency key already recorded returns the first outcome instead of a second step; the same
   key with a different event or actor is a conflict.

A unique violation (another writer took this seq or this key) is the usual conflict path, as the spec
shows; the 0-row compare-and-set is the second guard. The service only flushes: the caller owns the
transaction (``DatabaseService.transaction()``). A rejected step changes nothing and is reported with the kernel's reason and legal source. The
``clock`` actor is system-only: no request may fire it.
"""

from collections.abc import Callable, Collection, Iterable, Sequence
from dataclasses import dataclass
from datetime import datetime

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from sqlmodel import col

from hif_db.models import CaseEvent, SeiaCase
from hif_db.repositories.cases import CaseListing, CaseRepository
from platform_api.services import inbox, standing, step_records
from platform_api.services import seia_fsm_gen as fsm
from platform_api.services.case_facts import (
    DECLARATIONS,
    KIND_FACTS,
    Window,
    guard_facts,
    legal_day,
    participation_closed,
    undeclarable,
)
from platform_api.services.case_moves import (
    ALREADY_HOLDS,
    NOTHING_TO_ACT_ON,
    EnabledEvent,
    enabled_events,
    is_offered,
    offered_events,
)
from platform_api.services.notifications import fanout

# The public surface, with the guard-fact names re-exported from case_facts (callers read cases.<name>).
__all__ = [
    "ALREADY_HOLDS",
    "KERNEL_ROLES",
    "MAX_PAGE",
    "NOTHING_TO_ACT_ON",
    "SYSTEM_ACTORS",
    "UNIQUE_VIOLATION",
    "Assumption",
    "CaseNotFoundError",
    "EnabledEvent",
    "IdempotencyKeyReusedError",
    "StaleCaseError",
    "StepRejectedError",
    "SystemActorError",
    "Window",
    "apply_event",
    "enabled_events",
    "find_case",
    "get_case",
    "guard_facts",
    "history",
    "is_imported",
    "is_offered",
    "legal_day",
    "list_cases",
    "moves_from",
    "offered_events",
    "open_case",
    "participation_closed",
    "unknown_kernel_values",
]

SYSTEM_ACTORS = frozenset({fsm.Actor.CLOCK})
MAX_PAGE = 100
UNIQUE_VIOLATION = "23505"
KERNEL_ROLES = frozenset(a.value for a in fsm.Actor if a not in SYSTEM_ACTORS)


# A replay of a real expediente is read-only: no step, answer or upload is ever recorded on it.
READ_ONLY_MODE = "replay"
READ_ONLY = "El expediente real es de solo lectura"


RECORD_IN_TIME = frozenset({"within_reclamacion_period"})
"""In-time facts a replayed citizen's recurso keeps from its record: their period counts from a date it lacks."""


class CaseNotFoundError(LookupError):
    """No case has this id; the API maps it to 404."""


class SystemActorError(ValueError):
    """A request named a system-only actor; the API maps it to 422."""


class DeclarationNotAllowedError(ValueError):
    """A request declared a fact that this actor does not state with this step (ADR-0037)."""


class StaleCaseError(RuntimeError):
    """Another writer moved the case first; the API maps it to 409 and the client reloads."""


class IdempotencyKeyReusedError(ValueError):
    """The key already recorded a different event or actor on this case; the API maps it to 409."""


class StepRejectedError(Exception):
    """The kernel rejects the step; the API maps it to 409 with the reason and the legal source."""

    def __init__(self, rejection: fsm.Rejection) -> None:
        super().__init__(rejection.reason)
        self.rejection = rejection


@dataclass(frozen=True)
class Assumption:
    """Why a case starts at a state it was not stepped into (a snapshot, a demo), recorded as its
    first history row: kind ``assumption``, no event or actor, ``reason`` as its legal source."""

    reason: str
    idempotency_key: str


def open_case(
    session: Session,
    *,
    mode: str,
    state: fsm.State = fsm.State.IDEA,
    expediente_id: int | None = None,
    project_id: int | None = None,
    facts: Iterable[str] = (),
    assumption: Assumption | None = None,
) -> SeiaCase:
    """Open a case at ``state``. With ``assumption``, the case and its seq-1 assumption row are
    written together, the case already at version 1, so the first kernel step takes seq 2."""
    repo = CaseRepository(session)
    case = repo.add_case(
        SeiaCase(
            expediente_id=expediente_id,
            project_id=project_id,
            mode=mode,
            state=state.value,
            facts=sorted(set(facts)),
            version=0 if assumption is None else 1,
            kernel_sha256=fsm.KERNEL_SHA256,
        )
    )
    if assumption is not None:
        repo.append_event(
            CaseEvent(
                case_id=case.id,
                seq=1,
                kind="assumption",
                from_state=state.value,
                to_state=state.value,
                legal_source=assumption.reason,
                kernel_sha256=fsm.KERNEL_SHA256,
                idempotency_key=assumption.idempotency_key,
            )
        )
    return case


def list_cases(
    session: Session,
    *,
    actor: fsm.Actor | None,
    limit: int,
    seia_id: int | None = None,
    project_id: int | None = None,
    mode: str | None = None,
) -> list[CaseListing]:
    """Cases newest step first; with ``actor``, those waiting on it (``inbox``); the rest narrow."""
    states = None if actor is None else {state.value for state in inbox.waiting_states(actor)}
    return CaseRepository(session).listing(
        states=states, limit=limit, seia_id=seia_id, project_id=project_id, mode=mode
    )


FORK_KEY_PREFIX = "simulation:fork:"
"""A fork's assumption row (``services/simulations``) carries an idempotency key with this prefix."""


def opened_once(session: Session, assumption_key: str) -> SeiaCase | None:
    """Serialise the callers opening a case with this assumption key (until their transaction ends),
    then the case one of them already opened with it, if any: a retried request returns that one."""
    repo = CaseRepository(session)
    repo.serialize_on(assumption_key)
    return repo.opened_with(assumption_key)


def forked(session: Session, case_ids: Iterable[int]) -> set[int]:
    """Which of these cases are forks of a real expediente ("reproducir desde aquí"), not a seeded demo."""
    ids = list(case_ids)
    if not ids:
        return set()
    rows = session.scalars(
        select(col(CaseEvent.case_id)).where(
            col(CaseEvent.case_id).in_(ids),
            col(CaseEvent.kind) == "assumption",
            col(CaseEvent.idempotency_key).startswith(FORK_KEY_PREFIX),
        )
    )
    return set(rows)


def is_imported(listing: CaseListing) -> bool:
    """A replay case opened at its state (from the SEIA snapshot) with no kernel step of its own."""
    return listing.case.mode == "replay" and not listing.has_steps


def find_case(session: Session, *, expediente_id: int, mode: str) -> SeiaCase | None:
    """The expediente's earliest case of ``mode``, if it has one: how a seed finds what it opened."""
    return CaseRepository(session).first_for_expediente(expediente_id, mode)


def get_case(session: Session, case_id: int) -> SeiaCase:
    case = CaseRepository(session).get(case_id)
    if case is None:
        raise CaseNotFoundError(f"no case {case_id}")
    return case


def lock_case(session: Session, case_id: int) -> SeiaCase:
    """The case, share-locked until the caller's transaction ends: no kernel step on it commits in
    between, so a check on its state or history still holds when the caller writes."""
    case = CaseRepository(session).get_for_share(case_id)
    if case is None:
        raise CaseNotFoundError(f"no case {case_id}")
    return case


def history(session: Session, case_id: int) -> Sequence[CaseEvent]:
    return CaseRepository(session).history(case_id)


def histories(session: Session, case_ids: Collection[int]) -> dict[int, list[CaseEvent]]:
    """Several cases' histories in one query; a case with no history is absent."""
    return CaseRepository(session).histories(case_ids)


def apply_event(
    session: Session,
    case_id: int,
    event: fsm.Event,
    actor: fsm.Actor,
    *,
    idempotency_key: str,
    facts: Iterable[str] = (),
    declares: Iterable[str] = (),
    system: bool = False,
    triggered_by: str | None = None,
    occurred_at: datetime | None = None,
) -> SeiaCase:
    """Take one kernel step on the case, inside the caller's transaction. ``system`` is set only by
    the app's own timers (the clock) and seeds. ``triggered_by`` is the Cognito ``sub`` of the person
    who fired the step: everyone else on the case is told, in this transaction (ADR-0028).
    ``occurred_at`` is the step's legal time, when a record gives it (a replayed document's date);
    a live step has none. ``declares`` is what the actor states with this step, when the law makes
    that statement the fact (ADR-0037): judged with the step and kept in its guards, never stored on
    the case."""
    if actor in SYSTEM_ACTORS and not system:
        raise SystemActorError(f"{actor.value} is system-only and cannot be sent in a request")
    repo = CaseRepository(session)
    case = get_case(session, case_id)
    if (earlier := repo.by_key(case_id, idempotency_key)) is not None:
        return _first_outcome(case, earlier, event, actor)
    history = repo.history(case_id)
    if refused := undeclarable(event, actor, declares, history):
        raise DeclarationNotAllowedError(_refusal(event, actor, refused))
    state = fsm.State(case.state)
    # The caller's facts never set the case's kind: the filing step or the stored facts do (HIF-162).
    requested = (frozenset(facts) - frozenset(KIND_FACTS.values())) | frozenset(declares)
    known = _step_facts(
        session, case, history, event, actor, requested=requested, occurred_at=occurred_at, caller=triggered_by
    )
    result = fsm.step(state, event, actor, known)
    if isinstance(result, fsm.Rejection):
        raise StepRejectedError(result)
    version = case.version
    try:
        with session.begin_nested():
            step = CaseEvent(
                case_id=case_id,
                seq=version + 1,
                kind="step",
                event=result.event.value,
                actor=result.actor.value,
                from_state=result.source.value,
                to_state=result.target.value,
                guards=list(result.guards),
                inferred=result.inferred,
                legal_source=result.legal_source,
                kernel_sha256=fsm.KERNEL_SHA256,
                idempotency_key=idempotency_key,
                occurred_at=occurred_at,
                taken_by=None if triggered_by is None else standing.filer_key(triggered_by),
            )
            repo.append_event(step)
            if not repo.compare_and_set(
                case_id, expected_version=version, state=result.target.value, kernel_sha256=fsm.KERNEL_SHA256
            ):
                raise StaleCaseError(f"case {case_id} changed since version {version}; reload and retry")
            # The record the step stands for (a participation window, an ICSARA), in this savepoint (HIF-217).
            day = legal_day(occurred_at)
            step_records.on_step(session, case, result.event, known, day)
            after = (*history, step)
            next_moves = moves_from(result.target, guard_facts(after, case.facts, on=day), after)
            fanout.on_step(session, case, step, result, actions=next_moves, triggered_by=triggered_by)
    except IntegrityError as exc:
        # Only the unique keys of case_event mean another writer got there first; any other
        # violation is a bug, not a conflict.
        if getattr(exc.orig, "sqlstate", None) != UNIQUE_VIOLATION:
            raise
        if (earlier := repo.by_key(case_id, idempotency_key)) is not None:
            return _first_outcome(get_case(session, case_id), earlier, event, actor)
        raise StaleCaseError(f"case {case_id} changed since version {version}; reload and retry") from exc
    return get_case(session, case_id)


def _step_facts(
    session: Session,
    case: SeiaCase,
    history: Sequence[CaseEvent],
    event: fsm.Event,
    actor: fsm.Actor,
    *,
    requested: frozenset[str],
    occurred_at: datetime | None,
    caller: str | None,
) -> frozenset[str]:
    """The facts a step is judged on: stored and requested ones, those derived now, the caller's own
    standing (HIF-214), and what a replayed citizen's record proves (ADR-0037, J-25)."""
    known = guard_facts(history, frozenset(case.facts) | requested, on=legal_day(occurred_at))
    if caller is not None:
        # Standing from the caller's own steps and observations, never from the request (HIF-214).
        known |= standing.caller_facts(session, case, history, event, actor=actor, sub=caller)
    if occurred_at is not None and actor is fsm.Actor.CITIZEN:
        # A citizen's recurso replayed from its record: the SEA admitted it, so it was in time. A PAC
        # observer's 30 días run from their own notification of the RCA (Ley 19.300 arts. 20, 29), a date
        # the record lacks; the titular's run from the RCA, so the dates still decide theirs. A live step
        # has no occurred_at and its facts are never read (J-25).
        known |= requested & RECORD_IN_TIME
    return known


def _refusal(event: fsm.Event, actor: fsm.Actor, refused: frozenset[str]) -> str:
    message = f"{actor.value} no puede declarar {', '.join(sorted(refused))} con {event.value}"
    allowed = DECLARATIONS.get((event, actor))
    if allowed is not None and allowed.after is not None and refused <= allowed.facts:
        message += f": falta antes {allowed.after.value} ({allowed.legal_source})"
    return message


def moves_from(
    state: fsm.State, facts: Iterable[str], history: Sequence[CaseEvent] = ()
) -> Callable[[str], list[fanout.Action]]:
    """The moves a kernel role is offered from ``state`` (shared with the case screen, HIF-271)."""
    known = frozenset(facts)

    def moves(role: str) -> list[fanout.Action]:
        if role not in KERNEL_ROLES:
            return []
        return [fanout.Action(e.event, e.legal_source) for e in offered_events(state, fsm.Actor(role), known, history)]

    return moves


def _first_outcome(case: SeiaCase, earlier: CaseEvent, event: fsm.Event, actor: fsm.Actor) -> SeiaCase:
    if (earlier.event, earlier.actor) != (event.value, actor.value):
        raise IdempotencyKeyReusedError(
            f"key already used for {earlier.event} by {earlier.actor} on case {case.id}; use a new key"
        )
    return case


def unknown_kernel_values(session: Session) -> list[str]:
    """Stored states, events and actors the generated enums lack: the platform must not serve a case
    whose history it cannot read (design §5.5)."""
    members = {
        "state": {s.value for s in fsm.State},
        "event": {e.value for e in fsm.Event},
        "actor": {a.value for a in fsm.Actor},
    }
    stored = CaseRepository(session).stored_kernel_values()
    return [
        f"{kind} {value!r}" for kind in ("state", "event", "actor") for value in sorted(stored[kind] - members[kind])
    ]
