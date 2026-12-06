"""The moves a case view offers an actor: the kernel's rows from the case's state, what each still
misses, and what the actor may state with it (HIF-168, ADR-0037). Re-exported by ``cases``."""

from collections.abc import Iterable, Sequence
from dataclasses import dataclass, replace

from hif_db.models import CaseEvent
from platform_api.services import seia_fsm_gen as fsm
from platform_api.services import standing
from platform_api.services.case_facts import attainable, declarable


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


NOTHING_TO_ACT_ON = frozenset({"pac_open", "pac_unopened", "pcpi_open", "invalidacion_pending", "reposicion_pending"})
"""Guards whose absence means the move has nothing to act on (no open PAC or PCPI to close, a PAC
already opened or closed, no recurso waiting for a decision): not offered."""

ALREADY_HOLDS: dict[fsm.Event, str] = {fsm.Event.OPEN_PAC: "pac_open"}
"""Moves whose outcome already holds: an ordered DIA PAC and an EIA's count as open (HIF-168)."""


def offered_events(
    state: fsm.State, actor: fsm.Actor, facts: Iterable[str], history: Sequence[CaseEvent] = ()
) -> list[EnabledEvent]:
    """The moves a case view offers: the enabled events, less those with nothing to act on and those
    that can only be refused. Each lists what the actor may state with it (``declarable``, ADR-0037).

    A move refused for a fact the case can still come to hold (the ICE before participation closes)
    is still offered, with what is missing, so the kernel's refusal and its source are shown (HIF-168,
    rehearsal). One missing a fact no one can make true (the other instrument's kind, a fact the server
    neither derives nor stores) is not.
    """
    known = frozenset(facts)
    offered = []
    for e in enabled_events(state, actor, known):
        statable = declarable(e.event, actor, history)
        # A fact the caller's own record can give (HIF-214) may still come to hold: the move stays offered.
        if is_offered(e.event, e.missing_guards, known, statable | standing.attainable_for(e.event)):
            offered.append(replace(e, declarable=tuple(g for g in e.missing_guards if g in statable)))
    return offered


def is_offered(
    event: fsm.Event, missing_guards: Iterable[str], facts: frozenset[str], statable: frozenset[str] = frozenset()
) -> bool:
    """A case view offers a move unless it has nothing to act on, it misses a fact that can never come
    to hold on the case (nor be stated by the actor with the move), or its outcome already holds."""
    missing = set(missing_guards)
    return (
        not NOTHING_TO_ACT_ON & missing
        and all(attainable(g, facts, statable) for g in missing)
        and ALREADY_HOLDS.get(event) not in facts
    )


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
