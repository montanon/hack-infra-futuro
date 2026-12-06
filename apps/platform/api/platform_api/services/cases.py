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

from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass, replace
from datetime import datetime

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from sqlmodel import col

from hif_db.models import CaseEvent, SeiaCase
from hif_db.repositories.cases import CaseListing, CaseRepository
from platform_api.services import inbox, step_records
from platform_api.services import seia_fsm_gen as fsm
from platform_api.services.case_facts import (
    DECLARATIONS,
    KIND_FACTS,
    Window,
    declarable,
    guard_facts,
    legal_day,
    participation_closed,
    undeclarable,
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
class EnabledEvent:
    """An event the actor may fire from the case's state, and the facts still missing for it."""

    event: fsm.Event
    to_state: fsm.State
    legal_source: str
    missing_guards: tuple[str, ...]
    inferred: bool
    declarable: tuple[str, ...] = ()
    """The missing guards this actor may state with this step now (ADR-0037)."""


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


def history(session: Session, case_id: int) -> Sequence[CaseEvent]:
    return CaseRepository(session).history(case_id)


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
    known = guard_facts(history, frozenset(case.facts) | requested, on=legal_day(occurred_at))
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
            )
            repo.append_event(step)
            if not repo.compare_and_set(
                case_id, expected_version=version, state=result.target.value, kernel_sha256=fsm.KERNEL_SHA256
            ):
                raise StaleCaseError(f"case {case_id} changed since version {version}; reload and retry")
            # The record the step stands for (a participation window, an ICSARA), in this savepoint (HIF-217).
            step_records.on_step(session, case, result.event, known, legal_day(occurred_at))
            fanout.on_step(session, case, step, result, actions=moves_from(result.target), triggered_by=triggered_by)
    except IntegrityError as exc:
        # Only the unique keys of case_event mean another writer got there first; any other
        # violation is a bug, not a conflict.
        if getattr(exc.orig, "sqlstate", None) != UNIQUE_VIOLATION:
            raise
        if (earlier := repo.by_key(case_id, idempotency_key)) is not None:
            return _first_outcome(get_case(session, case_id), earlier, event, actor)
        raise StaleCaseError(f"case {case_id} changed since version {version}; reload and retry") from exc
    return get_case(session, case_id)


def _refusal(event: fsm.Event, actor: fsm.Actor, refused: frozenset[str]) -> str:
    message = f"{actor.value} no puede declarar {', '.join(sorted(refused))} con {event.value}"
    allowed = DECLARATIONS.get((event, actor))
    if allowed is not None and allowed.after is not None and refused <= allowed.facts:
        message += f": falta antes {allowed.after.value} ({allowed.legal_source})"
    return message


def moves_from(state: fsm.State) -> Callable[[str], list[fanout.Action]]:
    """What a kernel role may fire from ``state``, for the fan-out's "what to do next". A role the
    kernel does not know, or a system role, has nothing to do."""

    def moves(role: str) -> list[fanout.Action]:
        if role not in KERNEL_ROLES:
            return []
        return [fanout.Action(e.event, e.legal_source) for e in enabled_events(state, fsm.Actor(role))]

    return moves


def _first_outcome(case: SeiaCase, earlier: CaseEvent, event: fsm.Event, actor: fsm.Actor) -> SeiaCase:
    if (earlier.event, earlier.actor) != (event.value, actor.value):
        raise IdempotencyKeyReusedError(
            f"key already used for {earlier.event} by {earlier.actor} on case {case.id}; use a new key"
        )
    return case


NOTHING_TO_ACT_ON = frozenset({"pac_open", "pac_unopened", "pcpi_open", "invalidacion_pending", "reposicion_pending"})
"""Guards whose absence means the move has nothing to act on (no open PAC or PCPI to close, a PAC
already opened or closed, no recurso waiting for a decision): not offered."""

ALREADY_HOLDS: dict[fsm.Event, str] = {fsm.Event.OPEN_PAC: "pac_open"}
"""Moves whose outcome already holds: an ordered DIA PAC and an EIA's count as open (HIF-168)."""


def offered_events(
    state: fsm.State, actor: fsm.Actor, facts: Iterable[str], history: Sequence[CaseEvent] = ()
) -> list[EnabledEvent]:
    """The moves a case view offers: the enabled events, less those with nothing to act on.

    A move refused for another reason (the ICE before participation closes) is still offered, with
    what is missing, so the kernel's refusal and its source are shown (HIF-168, rehearsal).
    """
    known = frozenset(facts)
    return [
        replace(e, declarable=tuple(g for g in e.missing_guards if g in declarable(e.event, actor, history)))
        for e in enabled_events(state, actor, known)
        if is_offered(e.event, e.missing_guards, known)
    ]


def is_offered(event: fsm.Event, missing_guards: Iterable[str], facts: frozenset[str]) -> bool:
    """A case view offers a move unless it has nothing to act on, or its outcome already holds."""
    return not NOTHING_TO_ACT_ON & set(missing_guards) and ALREADY_HOLDS.get(event) not in facts


def enabled_events(state: fsm.State, actor: fsm.Actor, facts: Iterable[str] = ()) -> list[EnabledEvent]:
    """The events ``actor`` has a rule for in ``state``, with the guard facts not yet among ``facts``."""
    known = frozenset(facts)
    return [
        EnabledEvent(
            event=row.event,
            to_state=row.target,
            legal_source=row.legal_source,
            missing_guards=tuple(g for g in row.guards if g not in known),
            inferred=row.inferred,
        )
        for row in fsm.TABLE
        if row.source is state and row.actor is actor
    ]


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
