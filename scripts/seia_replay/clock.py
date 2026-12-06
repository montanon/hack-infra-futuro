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
| the reclamación decided (or the RCA reversed) | `becomes_firm` | `court_period_lapsed` | 30 before Ley 21.850, 20 from it | Ley 19.300 art. 20 inc. 4 (before); art. 20 e (from) |

The record gives the date of each act, not of its notification to each party, so a period counts
from the act's date. That can end a period a few days early, never late. So a reclamación filed
within its legal term but after the clock's end is rejected: the report then shows it after a
`becomes_firm` clock step. Not modelled: a DIA with conformity certification (10 días, art. 18 ter),
a new round after a substantive Adenda (10 días, art. 30 bis; RSEIA art. 96: the kernel closes it only by its
document, `close_new_participation_round`, and has no clock row for it), and a deemed rejection's court period (from the
certificate). A deadline the holiday
calendar cannot count (before 2021-01-01) is not guessed: the replay reports it.
"""

from dataclasses import dataclass, field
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
DECIDED = {
    State.DECIDED_ON_FAVOURABLE,
    State.DECIDED_ON_UNFAVOURABLE,
    State.REVERSED_TO_FAVOURABLE,  # a reversal also opens the court period (art. 20 e)
    State.REVERSED_TO_UNFAVOURABLE,
}
OUTSIDE_CALENDAR = "a period the holiday calendar (2021-2027) cannot count: its clock event is not fired"


@dataclass(frozen=True)
class Deadline:
    """A clock event and the fact its row needs, due once `last_day` has passed."""

    last_day: date
    event: Event
    fact: str
    opening: int = 0  # the PAC round it ends (the opening document's index); 0 for none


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


def deadline_after(accepted: Transition, day: date, kind: str, opening: int = 0) -> Deadline | str | None:
    """The deadline an accepted step on `day` starts, `OUTSIDE_CALENDAR` if the clock cannot count
    it, or None if the step starts no period."""
    period = _period(accepted, day, kind)
    if period is None:
        return None
    dias, event, fact, is_pac = period
    try:
        return Deadline(add_dias_habiles(day, dias), event, fact, opening if is_pac else 0)
    except CalendarRangeError:
        return OUTSIDE_CALENDAR


def due(pending: list[Deadline], before: date) -> list[Deadline]:
    """The deadlines that passed before `before`, in date order; they are removed from `pending`."""
    passed = sorted((d for d in pending if d.last_day < before), key=lambda d: d.last_day)
    for d in passed:
        pending.remove(d)
    return passed


@dataclass
class Participation:
    """Which participation rounds are open, one entry per opening document (by its index).

    A closing document closes the oldest open round of its kind. A PAC's deadline closes only its
    own round. A closing document for a round the clock already ended records that end: the
    replay skips it instead of rejecting it.
    """

    open: dict[str, list[int]] = field(default_factory=lambda: {"pac": [], "pcpi": []})
    lapsed: int = 0  # PAC rounds the clock ended whose closing document has not come yet

    def opens(self, kind: str, opening: int) -> None:
        self.open[kind].append(opening)

    def close(self, kind: str) -> str:
        """`closed`, `lapsed` (the clock already ended it) or `none` (nothing open)."""
        if self.open[kind]:
            self.open[kind].pop(0)
            return "closed"
        if kind == "pac" and self.lapsed:
            self.lapsed -= 1
            return "lapsed"
        return "none"

    def lapse(self, opening: int) -> None:
        if opening in self.open["pac"]:
            self.open["pac"].remove(opening)
            self.lapsed += 1

    def all_closed(self) -> bool:
        return not any(self.open.values())
