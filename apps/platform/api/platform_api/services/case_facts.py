"""Guard facts the server derives for a kernel step: participation windows, the case's kind, the
regime in force and the rounds taken. Never taken from a caller (ADR-0018, ADR-0033, judge review J-25).
"""

from collections.abc import Iterable, Mapping, Sequence
from datetime import UTC, date, datetime
from enum import StrEnum
from zoneinfo import ZoneInfo

from hif_db.models import CaseEvent
from platform_api.services import case_periods
from platform_api.services import seia_fsm_gen as fsm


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
    {
        "participation_closed",
        "pac_open",
        "pac_unopened",
        "pcpi_open",
        "invalidacion_pending",
        "reposicion_pending",
        "icsara_rounds_left",
        fsm.LAW_BEFORE_21850,
        fsm.LAW_FROM_21850,
    }
)
"""Guard facts computed at each step, from the history and the step's date, never stored nor taken
from a caller."""

KIND_FACTS: Mapping[str, str] = {"file_dia": "is_dia", "file_eia": "is_eia"}
"""The case's kind, from its filing step (`Seia/Phase1_2.lean`); stored only for a case opened past
filing (an import, a demo). Never taken from a caller (HIF-162)."""

SERVER_FACTS = DERIVED_FACTS | case_periods.PERIOD_FACTS
"""Facts the server can make true on a case later, from its history and the steps' dates."""


def attainable(fact: str, facts: frozenset[str]) -> bool:
    """Whether a later step on a case holding ``facts`` can find ``fact`` true. A request never brings
    facts: only one the server derives can come to hold, or the case's kind while it is unknown (the
    other instrument's never does). A fact neither derived nor stored on the case never holds."""
    if fact in KIND_FACTS.values():
        return not facts & frozenset(KIND_FACTS.values())
    return fact in SERVER_FACTS or fact in facts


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


def _pending(history: Sequence[CaseEvent], brought: set[fsm.Event], decided: set[fsm.Event]) -> bool:
    steps = [e.event for e in history if e.kind == "step"]
    return sum(e in brought for e in steps) > sum(e in decided for e in steps)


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
        # open_pac needs a PAC not yet opened nor closed by a step (the spec's OpenPac: pac = "due").
        "pac_unopened": not any(
            e.kind == "step" and e.event in _OPENS[Window.PAC] | _CLOSES[Window.PAC] for e in history
        ),
        # close_pcpi needs an open (or due) PCPI.
        "pcpi_open": not participation_closed(history, given, Window.PCPI),
        # A recurso is decided only while one is pending: more brought than decided (Ley 19.880 arts. 53, 59).
        "invalidacion_pending": _pending(history, {fsm.Event.REQUEST_INVALIDACION}, {fsm.Event.REJECT_INVALIDACION}),
        "reposicion_pending": _pending(
            history, {fsm.Event.FILE_REPOSICION}, {fsm.Event.REJECT_REPOSICION, fsm.Event.UPHOLD_REPOSICION}
        ),
        # Ordinary rounds: the ICSARA and one complementario (RSEIA arts. 41, 43, 53; judge review J-25).
        "icsara_rounds_left": sum(e.kind == "step" and e.event == fsm.Event.ISSUE_ICSARA for e in history)
        < ICSARA_ROUNDS,
    }
    # The periods the steps started, by their dates (HIF-215): never from a caller nor a stored fact.
    # A period whose starting step is in the history is judged by its dates alone; one started before the
    # history (an imported or seeded case) keeps the facts its record gives, since its dates are unknown.
    is_dia = "is_dia" in given
    dated = case_periods.dated_facts(history, is_dia=is_dia)
    periods = case_periods.facts_on(history, is_dia=is_dia, on=on)
    return (given - dated) | {fact for fact, holds in derived.items() if holds} | periods | {fsm.regime_fact(on)}


def legal_day(occurred_at: datetime | None) -> date:
    """The day a step is judged on: its legal time when a record gives one, else now, in Chile."""
    if occurred_at is not None and occurred_at.tzinfo is None:
        raise ValueError("occurred_at must carry its timezone: a naive time would be read as the host's")
    return (occurred_at or datetime.now(UTC)).astimezone(CHILE).date()
