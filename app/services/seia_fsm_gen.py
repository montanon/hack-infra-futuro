# GENERATED from formal/lean (sha256 1b0a04749231f45d5c7bd323849c6ea1cbf8ea28fd7584774e7becf57bd560b4) by scripts/gen_fsm.py.
# Do not edit: change the Lean table and run `make gen-fsm` (ADR-0016).
"""The SEIA workflow kernel, generated from the Lean transition table (ADR-0016)."""

from dataclasses import dataclass
from enum import StrEnum


class Actor(StrEnum):
    """Who can fire an event."""

    TITULAR = "titular"
    SEA = "sea"


class State(StrEnum):
    """Where a case is."""

    FILED = "filed"
    ADMITTED = "admitted"


class Event(StrEnum):
    """What happens to a case."""

    ADMIT = "admit"


@dataclass(frozen=True)
class Transition:
    """One row: from source, actor fires event and the case moves to target."""

    source: State
    event: Event
    actor: Actor
    target: State
    legal_source: str
    guard: str | None
    inferred: bool


@dataclass(frozen=True)
class Rejection:
    """Why a step is not allowed, and the rule that says so (None: no rule has this event here)."""

    reason: str
    legal_source: str | None


TABLE: tuple[Transition, ...] = (
    Transition(State.FILED, Event.ADMIT, Actor.SEA, State.ADMITTED, "RSEIA art. 31", None, False),
)


def transition(state: State, event: Event, actor: Actor) -> State | Rejection:
    """One step, as `Seia.step` in Lean: the first row matching state, event and actor."""
    rows = [t for t in TABLE if t.source is state and t.event is event]
    for t in rows:
        if t.actor is actor:
            return t.target
    if rows:
        allowed = ", ".join(sorted({t.actor.value for t in rows}))
        return Rejection(
            f"{actor.value} may not {event.value} a case in state {state.value}; only {allowed}", rows[0].legal_source
        )
    return Rejection(f"{event.value} is not allowed in state {state.value}", None)
