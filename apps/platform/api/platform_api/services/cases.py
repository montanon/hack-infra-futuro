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

from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass
from datetime import UTC, date, datetime
from enum import StrEnum
from zoneinfo import ZoneInfo

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from hif_db.models import CaseEvent, SeiaCase
from hif_db.repositories.cases import CaseListing, CaseRepository
from platform_api.services import seia_fsm_gen as fsm
from platform_api.services.notifications import fanout

SYSTEM_ACTORS = frozenset({fsm.Actor.CLOCK})
MAX_PAGE = 100
UNIQUE_VIOLATION = "23505"
KERNEL_ROLES = frozenset(a.value for a in fsm.Actor if a not in SYSTEM_ACTORS)


class Window(StrEnum):
    """A participation window of a case: the PAC, the indigenous consultation, a new round."""

    PAC = "pac"
    PCPI = "pcpi"
    NEW_ROUND = "new_participation_round"


_OPENS: dict[Window, frozenset[str]] = {
    Window.PAC: frozenset({fsm.Event.OPEN_PAC}),
    Window.PCPI: frozenset({fsm.Event.OPEN_PCPI}),
    Window.NEW_ROUND: frozenset({fsm.Event.OPEN_NEW_PARTICIPATION_ROUND}),
}
_CLOSES: dict[Window, frozenset[str]] = {
    Window.PAC: frozenset({fsm.Event.CLOSE_PAC, fsm.Event.PAC_PERIOD_ENDS}),
    Window.PCPI: frozenset({fsm.Event.CLOSE_PCPI}),
    Window.NEW_ROUND: frozenset({fsm.Event.CLOSE_NEW_PARTICIPATION_ROUND}),
}
DERIVED_FACTS = frozenset(
    {"participation_closed", "pac_open", "icsara_rounds_left", fsm.LAW_BEFORE_21850, fsm.LAW_FROM_21850}
)
"""Guard facts computed at each step, from the history and the step's date, never stored nor taken
from a caller."""

KIND_FACTS: Mapping[str, str] = {"file_dia": "is_dia", "file_eia": "is_eia"}
"""The case's kind, from its filing step (`Seia/Phase1_2.lean`); stored only for a case opened past
filing (an import, a demo). Never taken from a caller (HIF-162)."""

CHILE = ZoneInfo("America/Santiago")

ICSARA_ROUNDS = 2
"""The ICSARA and its complementario. The EIA's third round needs a justification the kernel does
not model yet, so it is not derived."""


def participation_closed(
    history: Sequence[CaseEvent],
    facts: Iterable[str],
    kind: Window | None = None,
    opened_on: datetime | None = None,
) -> bool:
    """No participation window of ``kind`` (any kind when None) is open, from the case's steps.

    A window is open while due or running, as the TLA spec's ParticipationClosed: an EIA's PAC from
    admission, a DIA's once ordered (Ley 19.300 arts. 29, 30 bis), a PCPI once the indigenous effect
    is established (RSEIA art. 85), each until its closing step; a new round from its opening step to
    its closing one (RSEIA arts. 92, 96). Two differences from the spec: the spec reopens the PAC
    itself for a new round, here the round is its own window, closed by its own step; and the spec
    closes only an open window, while the kernel's close steps have no guard, so a due window may be
    closed without an opening step (the demos close the PAC they start with). With ``opened_on``, the window opened on that date: only
    steps from then on count, so a close before it does not close it. One derivation for the case
    service and the participation windows (HIF-168; docs/design/data-model.md, derived facts).
    """
    kinds = list(Window) if kind is None else [kind]
    return not any(_window_open(history, frozenset(facts), k, opened_on) for k in kinds)


_DUE_FROM_THE_START: dict[Window, frozenset[str]] = {
    # An EIA's PAC opens with its extract (Ley 19.300 art. 29); a DIA's once ordered (`pac_due`, art. 30
    # bis): a request alone is not an order, and the SEA may refuse it. A PCPI is due once the
    # effect on an indigenous group is established (RSEIA art. 85), whether or not it has started.
    Window.PAC: frozenset({"is_eia", "pac_due"}),
    Window.PCPI: frozenset({"indigenous_directly_affected"}),
    Window.NEW_ROUND: frozenset(),
}


def _window_open(history: Sequence[CaseEvent], facts: frozenset[str], kind: Window, opened_on: datetime | None) -> bool:
    if opened_on is not None and opened_on.tzinfo is None:
        raise ValueError("opened_on must carry its timezone: the case's steps are stored with one")
    # A PCPI is an EIA's (RSEIA art. 85; the kernel's open_pcpi needs is_eia): a DIA's never comes due.
    eia_only = kind is Window.PCPI and "is_eia" not in facts
    is_open = opened_on is not None or (not eia_only and bool(_DUE_FROM_THE_START[kind] & facts))
    for event in history:
        if event.kind != "step" or event.event is None:
            continue
        when = event.occurred_at or event.recorded_at  # None only before the step is stored: it counts
        if opened_on is not None and when is not None and when < opened_on:
            continue
        if event.event in _OPENS[kind]:
            is_open = True
        elif event.event in _CLOSES[kind]:
            is_open = False
    return is_open


def guard_facts(history: Sequence[CaseEvent], facts: Iterable[str], *, on: date) -> frozenset[str]:
    """The facts a step on day ``on`` is judged on: ``facts`` without the derived ones, plus those
    derived now. The filing step, when the history has one, sets the case's kind over any stored
    kind; the regime is the law in force on ``on`` (ADR-0033)."""
    given = frozenset(facts) - DERIVED_FACTS
    # The latest filing decides: a case sent back to be filed (file_anew, an ordered entry) may file
    # the other instrument.
    filings = [
        KIND_FACTS[e.event] for e in history if e.kind == "step" and e.event is not None and e.event in KIND_FACTS
    ]
    if filings:
        given = given - frozenset(KIND_FACTS.values()) | {filings[-1]}
    derived = {
        "participation_closed": participation_closed(history, given),
        # close_pac needs an open PAC (HIF-168, rehearsal): the PAC window is not closed.
        "pac_open": not participation_closed(history, given, Window.PAC),
        # Ordinary rounds: the ICSARA and one complementario (RSEIA arts. 41, 43, 53; judge review J-25).
        "icsara_rounds_left": sum(e.kind == "step" and e.event == fsm.Event.ISSUE_ICSARA for e in history)
        < ICSARA_ROUNDS,
    }
    return given | {fact for fact, holds in derived.items() if holds} | {fsm.regime_fact(on)}


def legal_day(occurred_at: datetime | None) -> date:
    """The day a step is judged on: its legal time when a record gives one, else now, in Chile."""
    if occurred_at is not None and occurred_at.tzinfo is None:
        raise ValueError("occurred_at must carry its timezone: a naive time would be read as the host's")
    return (occurred_at or datetime.now(UTC)).astimezone(CHILE).date()


class CaseNotFoundError(LookupError):
    """No case has this id; the API maps it to 404."""


class SystemActorError(ValueError):
    """A request named a system-only actor; the API maps it to 422."""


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
    """Cases newest step first. With ``actor``, only those where the kernel gives that actor a rule
    from the case's current state: the cases waiting on that role now. ``seia_id``, ``project_id``
    and ``mode`` narrow to one expediente's cases, one project's and one kind of run."""
    states = None if actor is None else {row.source.value for row in fsm.TABLE if row.actor is actor}
    return CaseRepository(session).listing(
        states=states, limit=limit, seia_id=seia_id, project_id=project_id, mode=mode
    )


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
    system: bool = False,
    triggered_by: str | None = None,
    occurred_at: datetime | None = None,
) -> SeiaCase:
    """Take one kernel step on the case, inside the caller's transaction. ``system`` is set only by
    the app's own timers (the clock) and seeds. ``triggered_by`` is the Cognito ``sub`` of the person
    who fired the step: everyone else on the case is told, in this transaction (ADR-0028).
    ``occurred_at`` is the step's legal time, when a record gives it (a replayed document's date);
    a live step has none."""
    if actor in SYSTEM_ACTORS and not system:
        raise SystemActorError(f"{actor.value} is system-only and cannot be sent in a request")
    repo = CaseRepository(session)
    case = get_case(session, case_id)
    if (earlier := repo.by_key(case_id, idempotency_key)) is not None:
        return _first_outcome(case, earlier, event, actor)
    state = fsm.State(case.state)
    # The caller's facts never set the case's kind: the filing step or the stored facts do (HIF-162).
    requested = frozenset(facts) - frozenset(KIND_FACTS.values())
    known = guard_facts(repo.history(case_id), frozenset(case.facts) | requested, on=legal_day(occurred_at))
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


NOTHING_TO_ACT_ON = frozenset({"pac_open"})
"""Guards whose absence means the move has nothing to act on (no open PAC to close): not offered."""


def offered_events(state: fsm.State, actor: fsm.Actor, facts: Iterable[str]) -> list[EnabledEvent]:
    """The moves a case view offers: the enabled events, less those with nothing to act on.

    A move refused for another reason (the ICE before participation closes) is still offered, with
    what is missing, so the kernel's refusal and its source are shown (HIF-168, rehearsal).
    """
    return [e for e in enabled_events(state, actor, facts) if not NOTHING_TO_ACT_ON & set(e.missing_guards)]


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
