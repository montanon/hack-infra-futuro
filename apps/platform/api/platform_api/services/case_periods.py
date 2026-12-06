"""The legal periods a case's steps start, and when each one runs out (HIF-128, HIF-215).

Some steps happen because a period runs out, so no one takes them: the clock does. The periods, in
días hábiles counted from the day after the act (ADR-0031; corpus `seia/appeals-and-rca.md`,
`seia/participation.md`, official):

| Starts with | Clock event | Lapsed fact | Running fact | Días | Source |
|---|---|---|---|---|---|
| a DIA's PAC opening | `pac_period_ends` | `pac_period_lapsed` | none | 20 | Ley 19.300 art. 30 bis |
| the RCA | `becomes_firm` | `reclamacion_period_lapsed` | `within_reclamacion_period` | 30 | Ley 19.300 art. 20 |
| the reclamación decided (or the RCA reversed) | `becomes_firm` | `court_period_lapsed` | `within_court_period` | 30 before Ley 21.850, 20 from it | Ley 19.300 art. 20 inc. 4 (before); art. 20 e (from) |

Two more periods run from any act, with no clock event (``act_facts``): the reposición, 5 días hábiles (Ley
19.880 arts. 25, 59), and the invalidación, 1 año from Ley 21.850, 2 años before it (Ley 19.880 art. 53).
The act is the step that brought the case to its state; a clock step is no act.

The replay (`scripts/seia_replay/clock.py`) and the live clock (`case_clock`) share this table. A
period counts from the act's date, not its notification to each party: it can end a few days early,
never late. A period the holiday calendar cannot count (outside 2021-2027) is not guessed.
"""

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import UTC, date
from zoneinfo import ZoneInfo

from hif_db.models import CaseEvent
from platform_api.services import seia_fsm_gen as fsm

CHILE = ZoneInfo("America/Santiago")

RCA = frozenset({fsm.State.RCA_FAVOURABLE, fsm.State.RCA_UNFAVOURABLE})
DECIDED = frozenset(
    {
        fsm.State.DECIDED_ON_FAVOURABLE,
        fsm.State.DECIDED_ON_UNFAVOURABLE,
        fsm.State.REVERSED_TO_FAVOURABLE,  # a reversal also opens the court period (art. 20 e)
        fsm.State.REVERSED_TO_UNFAVOURABLE,
    }
)
_PAC_ENDS = frozenset({fsm.Event.CLOSE_PAC, fsm.Event.PAC_PERIOD_ENDS})
PERIOD_FACTS = frozenset(
    {"pac_period_lapsed", "reclamacion_period_lapsed", "within_reclamacion_period", "court_period_lapsed"}
)
"""Every fact a period of ``period_started`` governs: the server derives them from the steps' dates."""
APPEAL_FACTS = frozenset({"within_reposicion_period", "within_invalidacion_period", "within_court_period"})
"""In-time facts the server adds while their period runs and never takes away (HIF-215): counted from the
act, not its notification, a period can end early, so a replayed record's own in-time fact still stands
(#349). A live request carries no facts (J-25): on an app case the dates alone decide."""
REPOSICION_DIAS = 5
INVALIDACION_YEARS = {fsm.LAW_BEFORE_21850: 2, fsm.LAW_FROM_21850: 1}


@dataclass(frozen=True)
class Period:
    """A period a step starts: its length, the clock event that ends it, the fact that event needs, the
    fact that holds while it runs (if any), and whether it is a PAC's."""

    dias: int
    event: fsm.Event
    lapsed: str
    running: str | None = None
    pac: bool = False


@dataclass(frozen=True)
class Running:
    """A period running on a case: started on ``started_on``, its last día hábil ``last_day``."""

    period: Period
    started_on: date
    last_day: date
    started_by: int  # the starting step's seq: one clock step per period

    def lapsed_on(self, day: date) -> bool:
        return day > self.last_day


def period_started(event: fsm.Event, source: fsm.State, target: fsm.State, day: date, *, is_dia: bool) -> Period | None:
    """The period a step taken on ``day`` starts, or None."""
    if event is fsm.Event.OPEN_PAC and is_dia:
        return Period(20, fsm.Event.PAC_PERIOD_ENDS, "pac_period_lapsed", pac=True)
    if target in RCA and source not in RCA:
        return Period(30, fsm.Event.BECOMES_FIRM, "reclamacion_period_lapsed", "within_reclamacion_period")
    if target in DECIDED and source not in DECIDED:
        dias = 30 if fsm.regime_fact(day) == fsm.LAW_BEFORE_21850 else 20
        return Period(dias, fsm.Event.BECOMES_FIRM, "court_period_lapsed", "within_court_period")
    return None


def step_day(step: CaseEvent) -> date:
    """The day a recorded step was taken, in Chile: its legal time, else when it was recorded."""
    at = step.occurred_at or step.created_at
    if at is None:  # a step not yet flushed: its day would be a guess, and the clock's key with it
        raise ValueError(f"step {step.seq} has no time yet")
    return (at if at.tzinfo is not None else at.replace(tzinfo=UTC)).astimezone(CHILE).date()


def running(history: Sequence[CaseEvent], *, is_dia: bool) -> list[Running]:
    """The periods still running at the end of ``history``: a PAC's until a step closes it; any other
    while the case stays in the state the starting step entered. One the calendar cannot count is left out."""
    found: list[Running] = []
    steps = [e for e in history if e.kind == "step" and e.event is not None and e.to_state is not None]
    for n, step in enumerate(steps):
        if step.event is None or step.to_state is None:
            continue
        target = fsm.State(step.to_state)
        source = fsm.State(step.from_state) if step.from_state is not None else target
        day = step_day(step)
        period = period_started(fsm.Event(step.event), source, target, day, is_dia=is_dia)
        if period is None:
            continue
        later = steps[n + 1 :]
        if period.pac:
            if any(e.event in _PAC_ENDS for e in later):
                continue
        elif any(e.to_state != step.to_state for e in later):  # the case left the state the period runs in
            continue
        try:
            found.append(Running(period, day, fsm.add_dias_habiles(day, period.dias), step.seq))
        except fsm.CalendarRangeError:
            continue
    return found


def facts_on(history: Sequence[CaseEvent], *, is_dia: bool, on: date) -> frozenset[str]:
    """The period facts that hold on ``on``: each running period's ``running`` fact, or its ``lapsed`` fact."""
    held: set[str] = set()
    for r in running(history, is_dia=is_dia):
        if r.lapsed_on(on):
            held.add(r.period.lapsed)
        elif r.period.running is not None:
            held.add(r.period.running)
    return frozenset(held)


def dated_facts(history: Sequence[CaseEvent], *, is_dia: bool) -> frozenset[str]:
    """The facts of every period a step in ``history`` started: the dates decide them, never a caller."""
    governed: set[str] = set()
    for step in history:
        if step.kind != "step" or step.event is None or step.to_state is None:
            continue
        target = fsm.State(step.to_state)
        source = fsm.State(step.from_state) if step.from_state is not None else target
        period = period_started(fsm.Event(step.event), source, target, step_day(step), is_dia=is_dia)
        if period is not None:
            governed |= {period.lapsed} | ({period.running} if period.running is not None else set())
    return frozenset(governed - APPEAL_FACTS)


def act_facts(history: Sequence[CaseEvent], *, on: date) -> frozenset[str]:
    """The reposición and invalidación periods open on ``on`` against the act that brought the case to its
    state: the last step not taken by the clock."""
    acts = [e for e in history if e.kind == "step" and e.to_state is not None and e.actor != fsm.Actor.CLOCK.value]
    if not acts:
        return frozenset()
    day = step_day(acts[-1])
    held = set()
    if on <= _years_after(day, INVALIDACION_YEARS[fsm.regime_fact(day)]):
        held.add("within_invalidacion_period")
    try:
        if on <= fsm.add_dias_habiles(day, REPOSICION_DIAS):
            held.add("within_reposicion_period")
    except fsm.CalendarRangeError:  # a day the calendar cannot count is not guessed
        pass
    return frozenset(held)


def _years_after(day: date, years: int) -> date:
    """The same calendar day ``years`` later; 29 February falls on the 28th."""
    try:
        return day.replace(year=day.year + years)
    except ValueError:
        return day.replace(year=day.year + years, day=28)
