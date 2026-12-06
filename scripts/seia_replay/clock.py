"""Clock events the replay fires between documents (HIF-128).

Some steps happen because a period runs out, so no document records them. After an accepted step
that starts such a period, the replay notes its deadline (`deadline_after`); before each later
document, and after the last, it fires every clock event whose deadline has passed (`due`).

The periods, in días hábiles counted from the day after the act (ADR-0031; corpus
`seia/appeals-and-rca.md`, `seia/participation.md`, official):

| Starts with | Clock event | Fact | Días | Source |
|---|---|---|---|---|
| a DIA's PAC opening | `pac_period_ends` | `pac_period_lapsed` | 20 | Ley 19.300 art. 30 bis |
| the RCA | `becomes_firm` | `reclamacion_period_lapsed` | 30 | Ley 19.300 art. 20 |
| the reclamación decided | `becomes_firm` | `court_period_lapsed` | 30 before Ley 21.850, 20 from it | Ley 19.300 art. 20 inc. 4 (before); art. 20 e (from) |

The record gives the date of each act, not of its notification to each party, so a period counts
from the act's date. That can end a period a few days early, never late. A deadline the holiday
calendar cannot count (before 2021-01-01) is not guessed: the replay reports it.
"""

from dataclasses import dataclass
from datetime import date

from platform_api.services.seia_fsm_gen import (
    LAW_BEFORE_21850,
    CalendarRangeError,
    Event,
    State,
    Transition,
    add_dias_habiles,
    regime_fact,
)

RCA = {State.RCA_FAVOURABLE, State.RCA_UNFAVOURABLE}
DECIDED = {State.DECIDED_ON_FAVOURABLE, State.DECIDED_ON_UNFAVOURABLE}
OUTSIDE_CALENDAR = "a period the holiday calendar (2021-2027) cannot count: its clock event is not fired"


@dataclass(frozen=True)
class Deadline:
    """A clock event and the fact its row needs, due once `last_day` has passed."""

    last_day: date
    event: Event
    fact: str
    closes_pac: bool = False


def _period(accepted: Transition, day: date, kind: str) -> tuple[int, Event, str, bool] | None:
    """The period an accepted step starts: its length in días, clock event, fact, and whether it is a PAC."""
    if accepted.event is Event.OPEN_PAC and kind == "dia":
        return 20, Event.PAC_PERIOD_ENDS, "pac_period_lapsed", True
    if accepted.target in RCA and accepted.source not in RCA:
        return 30, Event.BECOMES_FIRM, "reclamacion_period_lapsed", False
    if accepted.target in DECIDED and accepted.source not in DECIDED:
        dias = 30 if regime_fact(day) == LAW_BEFORE_21850 else 20
        return dias, Event.BECOMES_FIRM, "court_period_lapsed", False
    return None


def deadline_after(accepted: Transition, day: date, kind: str) -> Deadline | str | None:
    """The deadline an accepted step on `day` starts, `OUTSIDE_CALENDAR` if the clock cannot count
    it, or None if the step starts no period."""
    period = _period(accepted, day, kind)
    if period is None:
        return None
    dias, event, fact, closes_pac = period
    try:
        return Deadline(add_dias_habiles(day, dias), event, fact, closes_pac)
    except CalendarRangeError:
        return OUTSIDE_CALENDAR


def due(pending: list[Deadline], before: date) -> list[Deadline]:
    """The deadlines that passed before `before`, in date order; they are removed from `pending`."""
    passed = sorted((d for d in pending if d.last_day < before), key=lambda d: d.last_day)
    for d in passed:
        pending.remove(d)
    return passed
