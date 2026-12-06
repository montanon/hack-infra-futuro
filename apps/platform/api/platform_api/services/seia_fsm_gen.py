# GENERATED from formal/lean (sha256 8093b502e9334a2541b6218c38badb17bdc2fde813d8ce082b1dd2ef216bcf5f) by scripts/gen_fsm.py.
# Do not edit: change the Lean table and run `make gen-fsm` (ADR-0018).
"""The SEIA workflow kernel, generated from the Lean transition table (ADR-0018)."""

from dataclasses import dataclass
from enum import StrEnum


class Actor(StrEnum):
    """Who can fire an event."""

    TITULAR = "titular"
    SEA = "sea"
    SMA = "sma"
    OAECA = "oaeca"
    CITIZEN = "citizen"
    COURT = "court"


class State(StrEnum):
    """Where a case is."""

    IDEA = "idea"
    PERTINENCIA_REQUESTED = "pertinencia_requested"
    NOT_REQUIRED = "not_required"
    OUTSIDE_SEIA = "outside_seia"
    TO_BE_FILED = "to_be_filed"
    FILED = "filed"
    INADMISSIBLE = "inadmissible"
    ADMITTED = "admitted"
    AWAITING_ADENDA = "awaiting_adenda"
    ADENDA_REVIEW = "adenda_review"
    NEW_PARTICIPATION_ROUND = "new_participation_round"
    EARLY_TERMINATED = "early_terminated"
    REPOSICION_PENDING = "reposicion_pending"
    RETURNED = "returned"
    WITHDRAWN = "withdrawn"
    ICE_ISSUED = "ice_issued"


class Event(StrEnum):
    """What happens to a case."""

    REQUEST_PERTINENCIA = "request_pertinencia"
    PERTINENCIA_MUST_ENTER = "pertinencia_must_enter"
    PERTINENCIA_NEED_NOT_ENTER = "pertinencia_need_not_enter"
    ASSESS_LISTED = "assess_listed"
    ASSESS_NOT_LISTED = "assess_not_listed"
    ENTER_VOLUNTARILY = "enter_voluntarily"
    STAY_OUTSIDE = "stay_outside"
    SMA_REQUIRES_ENTRY = "sma_requires_entry"
    COMPLIANCE_PROGRAMME_SENDS_IN = "compliance_programme_sends_in"
    COURT_ORDERS_ENTRY = "court_orders_entry"
    FILE_DIA = "file_dia"
    FILE_EIA = "file_eia"
    REQUEST_URGENCY = "request_urgency"
    DECLARE_SPECIAL_REGIME = "declare_special_regime"
    ADMIT = "admit"
    DECLARE_INADMISSIBLE = "declare_inadmissible"
    PUBLISH_EXTRACT = "publish_extract"
    PUBLISH_DIA_LIST = "publish_dia_list"
    PUBLISH_RADIO_NOTICES = "publish_radio_notices"
    AGENCY_REPORT = "agency_report"
    NOTIFY_SMA_OF_PAS = "notify_sma_of_pas"
    REQUEST_PAC = "request_pac"
    OPEN_PAC = "open_pac"
    CLOSE_PAC = "close_pac"
    OPEN_PCPI = "open_pcpi"
    CLOSE_PCPI = "close_pcpi"
    HOLD_INDIGENOUS_MEETINGS = "hold_indigenous_meetings"
    ISSUE_ICSARA = "issue_icsara"
    FILE_ADENDA = "file_adenda"
    ADENDA_LAPSED = "adenda_lapsed"
    OPEN_NEW_PARTICIPATION_ROUND = "open_new_participation_round"
    CLOSE_NEW_PARTICIPATION_ROUND = "close_new_participation_round"
    TERMINATE_EARLY = "terminate_early"
    FILE_REPOSICION = "file_reposicion"
    UPHOLD_REPOSICION = "uphold_reposicion"
    REJECT_REPOSICION = "reject_reposicion"
    TERMINATION_FIRM = "termination_firm"
    WITHDRAW = "withdraw"
    ISSUE_ICE = "issue_ice"


@dataclass(frozen=True)
class Transition:
    """One row: from source, actor fires event and the case moves to target."""

    source: State
    event: Event
    actor: Actor
    target: State
    legal_source: str
    guards: tuple[str, ...]
    inferred: bool


@dataclass(frozen=True)
class Rejection:
    """Why a step is not allowed, and the rule that says so (None: no rule has this event here)."""

    reason: str
    legal_source: str | None


TERMINAL: frozenset[State] = frozenset({State.INADMISSIBLE, State.RETURNED, State.WITHDRAWN})
"""Dead ends: no event moves the case on."""

CLOCK_STOPPED: frozenset[State] = frozenset({State.AWAITING_ADENDA, State.NEW_PARTICIPATION_ROUND})
"""States in which the legal clock does not run."""

TABLE: tuple[Transition, ...] = (
    Transition(
        State.IDEA, Event.REQUEST_PERTINENCIA, Actor.TITULAR, State.PERTINENCIA_REQUESTED, "RSEIA art. 26", (), False
    ),
    Transition(
        State.PERTINENCIA_REQUESTED,
        Event.PERTINENCIA_MUST_ENTER,
        Actor.SEA,
        State.TO_BE_FILED,
        "RSEIA art. 26",
        (),
        False,
    ),
    Transition(
        State.PERTINENCIA_REQUESTED,
        Event.PERTINENCIA_NEED_NOT_ENTER,
        Actor.SEA,
        State.NOT_REQUIRED,
        "RSEIA art. 26",
        (),
        False,
    ),
    Transition(
        State.IDEA,
        Event.ASSESS_LISTED,
        Actor.TITULAR,
        State.TO_BE_FILED,
        "Ley 19.300 art. 10; RSEIA arts. 2 g, 3",
        (),
        False,
    ),
    Transition(
        State.IDEA,
        Event.ASSESS_NOT_LISTED,
        Actor.TITULAR,
        State.NOT_REQUIRED,
        "Ley 19.300 art. 10; RSEIA art. 3",
        (),
        False,
    ),
    Transition(
        State.NOT_REQUIRED, Event.ENTER_VOLUNTARILY, Actor.TITULAR, State.TO_BE_FILED, "Ley 19.300 art. 9", (), False
    ),
    Transition(
        State.OUTSIDE_SEIA, Event.ENTER_VOLUNTARILY, Actor.TITULAR, State.TO_BE_FILED, "Ley 19.300 art. 9", (), False
    ),
    Transition(
        State.NOT_REQUIRED, Event.STAY_OUTSIDE, Actor.TITULAR, State.OUTSIDE_SEIA, "Ley 19.300 art. 9", (), False
    ),
    Transition(
        State.TO_BE_FILED,
        Event.FILE_DIA,
        Actor.TITULAR,
        State.FILED,
        "Ley 19.300 arts. 11, 18; RSEIA arts. 19, 107",
        ("no_art_11_effect",),
        False,
    ),
    Transition(
        State.TO_BE_FILED,
        Event.FILE_EIA,
        Actor.TITULAR,
        State.FILED,
        "Ley 19.300 art. 11; RSEIA arts. 18, 107",
        (),
        False,
    ),
    Transition(State.IDEA, Event.SMA_REQUIRES_ENTRY, Actor.SMA, State.TO_BE_FILED, "LOSMA art. 3 i-k", (), False),
    Transition(
        State.PERTINENCIA_REQUESTED,
        Event.SMA_REQUIRES_ENTRY,
        Actor.SMA,
        State.TO_BE_FILED,
        "LOSMA art. 3 i-k",
        (),
        False,
    ),
    Transition(
        State.NOT_REQUIRED, Event.SMA_REQUIRES_ENTRY, Actor.SMA, State.TO_BE_FILED, "LOSMA art. 3 i-k", (), False
    ),
    Transition(
        State.OUTSIDE_SEIA, Event.SMA_REQUIRES_ENTRY, Actor.SMA, State.TO_BE_FILED, "LOSMA art. 3 i-k", (), False
    ),
    Transition(
        State.IDEA,
        Event.COMPLIANCE_PROGRAMME_SENDS_IN,
        Actor.SMA,
        State.TO_BE_FILED,
        "LOSMA art. 42 (compliance programme)",
        (),
        True,
    ),
    Transition(
        State.PERTINENCIA_REQUESTED,
        Event.COMPLIANCE_PROGRAMME_SENDS_IN,
        Actor.SMA,
        State.TO_BE_FILED,
        "LOSMA art. 42 (compliance programme)",
        (),
        True,
    ),
    Transition(
        State.NOT_REQUIRED,
        Event.COMPLIANCE_PROGRAMME_SENDS_IN,
        Actor.SMA,
        State.TO_BE_FILED,
        "LOSMA art. 42 (compliance programme)",
        (),
        True,
    ),
    Transition(
        State.OUTSIDE_SEIA,
        Event.COMPLIANCE_PROGRAMME_SENDS_IN,
        Actor.SMA,
        State.TO_BE_FILED,
        "LOSMA art. 42 (compliance programme)",
        (),
        True,
    ),
    Transition(
        State.IDEA,
        Event.COURT_ORDERS_ENTRY,
        Actor.COURT,
        State.TO_BE_FILED,
        "court ruling (process-map.md, phase 0)",
        (),
        True,
    ),
    Transition(
        State.PERTINENCIA_REQUESTED,
        Event.COURT_ORDERS_ENTRY,
        Actor.COURT,
        State.TO_BE_FILED,
        "court ruling (process-map.md, phase 0)",
        (),
        True,
    ),
    Transition(
        State.NOT_REQUIRED,
        Event.COURT_ORDERS_ENTRY,
        Actor.COURT,
        State.TO_BE_FILED,
        "court ruling (process-map.md, phase 0)",
        (),
        True,
    ),
    Transition(
        State.OUTSIDE_SEIA,
        Event.COURT_ORDERS_ENTRY,
        Actor.COURT,
        State.TO_BE_FILED,
        "court ruling (process-map.md, phase 0)",
        (),
        True,
    ),
    Transition(State.FILED, Event.ADMIT, Actor.SEA, State.ADMITTED, "RSEIA art. 31", (), False),
    Transition(State.FILED, Event.DECLARE_INADMISSIBLE, Actor.SEA, State.INADMISSIBLE, "RSEIA art. 31", (), False),
    Transition(State.ADMITTED, Event.ISSUE_ICSARA, Actor.SEA, State.AWAITING_ADENDA, "RSEIA arts. 38, 50", (), False),
    Transition(
        State.ADENDA_REVIEW,
        Event.ISSUE_ICSARA,
        Actor.SEA,
        State.AWAITING_ADENDA,
        "RSEIA arts. 41, 43, 53",
        ("icsara_rounds_left",),
        False,
    ),
    Transition(
        State.AWAITING_ADENDA,
        Event.FILE_ADENDA,
        Actor.TITULAR,
        State.ADENDA_REVIEW,
        "RSEIA arts. 38, 41, 50, 53",
        (),
        False,
    ),
    Transition(
        State.AWAITING_ADENDA,
        Event.ADENDA_LAPSED,
        Actor.SEA,
        State.ICE_ISSUED,
        "RSEIA arts. 37, 41, 43, 53-55",
        ("adenda_deadline_lapsed", "participation_closed"),
        False,
    ),
    Transition(
        State.ADENDA_REVIEW,
        Event.OPEN_NEW_PARTICIPATION_ROUND,
        Actor.SEA,
        State.NEW_PARTICIPATION_ROUND,
        "Ley 19.300 arts. 29, 30 bis; RSEIA arts. 92, 96",
        ("adenda_substantive", "new_round_due"),
        False,
    ),
    Transition(
        State.NEW_PARTICIPATION_ROUND,
        Event.CLOSE_NEW_PARTICIPATION_ROUND,
        Actor.SEA,
        State.ADENDA_REVIEW,
        "RSEIA arts. 92, 96",
        (),
        False,
    ),
    Transition(
        State.ADMITTED,
        Event.ISSUE_ICE,
        Actor.SEA,
        State.ICE_ISSUED,
        "RSEIA arts. 44, 56",
        ("participation_closed",),
        False,
    ),
    Transition(
        State.ADENDA_REVIEW,
        Event.ISSUE_ICE,
        Actor.SEA,
        State.ICE_ISSUED,
        "RSEIA arts. 44, 56",
        ("participation_closed",),
        False,
    ),
    Transition(
        State.ADMITTED,
        Event.TERMINATE_EARLY,
        Actor.SEA,
        State.EARLY_TERMINATED,
        "Ley 19.300 arts. 15 bis, 18 bis; RSEIA arts. 36, 48",
        ("within_early_termination_window",),
        False,
    ),
    Transition(
        State.EARLY_TERMINATED,
        Event.FILE_REPOSICION,
        Actor.TITULAR,
        State.REPOSICION_PENDING,
        "Ley 19.300 arts. 15 bis, 18 bis",
        (),
        False,
    ),
    Transition(
        State.EARLY_TERMINATED,
        Event.TERMINATION_FIRM,
        Actor.SEA,
        State.RETURNED,
        "Ley 19.300 arts. 15 bis, 18 bis",
        ("reposicion_period_lapsed",),
        True,
    ),
    Transition(
        State.REPOSICION_PENDING,
        Event.UPHOLD_REPOSICION,
        Actor.SEA,
        State.ADMITTED,
        "Ley 19.300 arts. 15 bis, 18 bis",
        (),
        False,
    ),
    Transition(
        State.REPOSICION_PENDING,
        Event.REJECT_REPOSICION,
        Actor.SEA,
        State.RETURNED,
        "Ley 19.300 arts. 15 bis, 18 bis",
        (),
        False,
    ),
    Transition(State.FILED, Event.WITHDRAW, Actor.TITULAR, State.WITHDRAWN, "Ley 19.880 art. 42", (), False),
    Transition(State.EARLY_TERMINATED, Event.WITHDRAW, Actor.TITULAR, State.WITHDRAWN, "Ley 19.880 art. 42", (), False),
    Transition(
        State.REPOSICION_PENDING, Event.WITHDRAW, Actor.TITULAR, State.WITHDRAWN, "Ley 19.880 art. 42", (), False
    ),
    Transition(State.ADMITTED, Event.WITHDRAW, Actor.TITULAR, State.WITHDRAWN, "Ley 19.880 art. 42", (), False),
    Transition(State.AWAITING_ADENDA, Event.WITHDRAW, Actor.TITULAR, State.WITHDRAWN, "Ley 19.880 art. 42", (), False),
    Transition(State.ADENDA_REVIEW, Event.WITHDRAW, Actor.TITULAR, State.WITHDRAWN, "Ley 19.880 art. 42", (), False),
    Transition(
        State.NEW_PARTICIPATION_ROUND, Event.WITHDRAW, Actor.TITULAR, State.WITHDRAWN, "Ley 19.880 art. 42", (), False
    ),
    Transition(State.FILED, Event.REQUEST_URGENCY, Actor.TITULAR, State.FILED, "RSEIA art. 67", ("is_eia",), False),
    Transition(
        State.FILED, Event.DECLARE_SPECIAL_REGIME, Actor.TITULAR, State.FILED, "Ley 19.300 art. 25 septies", (), False
    ),
    Transition(
        State.ADMITTED,
        Event.PUBLISH_EXTRACT,
        Actor.TITULAR,
        State.ADMITTED,
        "Ley 19.300 art. 28; RSEIA arts. 32, 88",
        ("is_eia",),
        False,
    ),
    Transition(
        State.AWAITING_ADENDA,
        Event.PUBLISH_EXTRACT,
        Actor.TITULAR,
        State.AWAITING_ADENDA,
        "Ley 19.300 art. 28; RSEIA arts. 32, 88",
        ("is_eia",),
        False,
    ),
    Transition(
        State.ADENDA_REVIEW,
        Event.PUBLISH_EXTRACT,
        Actor.TITULAR,
        State.ADENDA_REVIEW,
        "Ley 19.300 art. 28; RSEIA arts. 32, 88",
        ("is_eia",),
        False,
    ),
    Transition(
        State.NEW_PARTICIPATION_ROUND,
        Event.PUBLISH_EXTRACT,
        Actor.TITULAR,
        State.NEW_PARTICIPATION_ROUND,
        "Ley 19.300 art. 28; RSEIA arts. 32, 88",
        ("is_eia",),
        False,
    ),
    Transition(
        State.ADMITTED, Event.PUBLISH_DIA_LIST, Actor.SEA, State.ADMITTED, "Ley 19.300 art. 30", ("is_dia",), True
    ),
    Transition(
        State.AWAITING_ADENDA,
        Event.PUBLISH_DIA_LIST,
        Actor.SEA,
        State.AWAITING_ADENDA,
        "Ley 19.300 art. 30",
        ("is_dia",),
        True,
    ),
    Transition(
        State.ADENDA_REVIEW,
        Event.PUBLISH_DIA_LIST,
        Actor.SEA,
        State.ADENDA_REVIEW,
        "Ley 19.300 art. 30",
        ("is_dia",),
        True,
    ),
    Transition(
        State.NEW_PARTICIPATION_ROUND,
        Event.PUBLISH_DIA_LIST,
        Actor.SEA,
        State.NEW_PARTICIPATION_ROUND,
        "Ley 19.300 art. 30",
        ("is_dia",),
        True,
    ),
    Transition(
        State.ADMITTED, Event.PUBLISH_RADIO_NOTICES, Actor.TITULAR, State.ADMITTED, "Ley 19.300 art. 30 ter", (), False
    ),
    Transition(
        State.AWAITING_ADENDA,
        Event.PUBLISH_RADIO_NOTICES,
        Actor.TITULAR,
        State.AWAITING_ADENDA,
        "Ley 19.300 art. 30 ter",
        (),
        False,
    ),
    Transition(
        State.ADENDA_REVIEW,
        Event.PUBLISH_RADIO_NOTICES,
        Actor.TITULAR,
        State.ADENDA_REVIEW,
        "Ley 19.300 art. 30 ter",
        (),
        False,
    ),
    Transition(
        State.NEW_PARTICIPATION_ROUND,
        Event.PUBLISH_RADIO_NOTICES,
        Actor.TITULAR,
        State.NEW_PARTICIPATION_ROUND,
        "Ley 19.300 art. 30 ter",
        (),
        False,
    ),
    Transition(
        State.ADMITTED,
        Event.AGENCY_REPORT,
        Actor.OAECA,
        State.ADMITTED,
        "Ley 19.300 arts. 8, 9 ter; RSEIA art. 107",
        (),
        False,
    ),
    Transition(
        State.ADENDA_REVIEW,
        Event.AGENCY_REPORT,
        Actor.OAECA,
        State.ADENDA_REVIEW,
        "Ley 19.300 arts. 8, 9 ter; RSEIA art. 107",
        (),
        False,
    ),
    Transition(
        State.FILED,
        Event.NOTIFY_SMA_OF_PAS,
        Actor.OAECA,
        State.FILED,
        "RSEIA art. 109; Ley 19.300 art. 24",
        ("pas_requested",),
        False,
    ),
    Transition(
        State.ADMITTED,
        Event.NOTIFY_SMA_OF_PAS,
        Actor.OAECA,
        State.ADMITTED,
        "RSEIA art. 109; Ley 19.300 art. 24",
        ("pas_requested",),
        False,
    ),
    Transition(
        State.AWAITING_ADENDA,
        Event.NOTIFY_SMA_OF_PAS,
        Actor.OAECA,
        State.AWAITING_ADENDA,
        "RSEIA art. 109; Ley 19.300 art. 24",
        ("pas_requested",),
        False,
    ),
    Transition(
        State.ADENDA_REVIEW,
        Event.NOTIFY_SMA_OF_PAS,
        Actor.OAECA,
        State.ADENDA_REVIEW,
        "RSEIA art. 109; Ley 19.300 art. 24",
        ("pas_requested",),
        False,
    ),
    Transition(
        State.NEW_PARTICIPATION_ROUND,
        Event.NOTIFY_SMA_OF_PAS,
        Actor.OAECA,
        State.NEW_PARTICIPATION_ROUND,
        "RSEIA art. 109; Ley 19.300 art. 24",
        ("pas_requested",),
        False,
    ),
    Transition(
        State.ADMITTED,
        Event.REQUEST_PAC,
        Actor.CITIZEN,
        State.ADMITTED,
        "Ley 19.300 art. 30 bis; RSEIA art. 94",
        ("is_dia",),
        False,
    ),
    Transition(
        State.ADMITTED,
        Event.OPEN_PAC,
        Actor.SEA,
        State.ADMITTED,
        "Ley 19.300 arts. 29, 30 bis; RSEIA arts. 90, 94",
        ("pac_due",),
        False,
    ),
    Transition(State.ADMITTED, Event.CLOSE_PAC, Actor.SEA, State.ADMITTED, "Ley 19.300 arts. 29, 30 bis", (), False),
    Transition(
        State.AWAITING_ADENDA,
        Event.CLOSE_PAC,
        Actor.SEA,
        State.AWAITING_ADENDA,
        "Ley 19.300 arts. 29, 30 bis",
        (),
        False,
    ),
    Transition(
        State.ADENDA_REVIEW, Event.CLOSE_PAC, Actor.SEA, State.ADENDA_REVIEW, "Ley 19.300 arts. 29, 30 bis", (), False
    ),
    Transition(
        State.NEW_PARTICIPATION_ROUND,
        Event.CLOSE_PAC,
        Actor.SEA,
        State.NEW_PARTICIPATION_ROUND,
        "Ley 19.300 arts. 29, 30 bis",
        (),
        False,
    ),
    Transition(
        State.ADMITTED,
        Event.OPEN_PCPI,
        Actor.SEA,
        State.ADMITTED,
        "RSEIA art. 85",
        ("is_eia", "indigenous_directly_affected"),
        False,
    ),
    Transition(State.ADMITTED, Event.CLOSE_PCPI, Actor.SEA, State.ADMITTED, "RSEIA art. 85", (), False),
    Transition(State.AWAITING_ADENDA, Event.CLOSE_PCPI, Actor.SEA, State.AWAITING_ADENDA, "RSEIA art. 85", (), False),
    Transition(State.ADENDA_REVIEW, Event.CLOSE_PCPI, Actor.SEA, State.ADENDA_REVIEW, "RSEIA art. 85", (), False),
    Transition(
        State.NEW_PARTICIPATION_ROUND,
        Event.CLOSE_PCPI,
        Actor.SEA,
        State.NEW_PARTICIPATION_ROUND,
        "RSEIA art. 85",
        (),
        False,
    ),
    Transition(
        State.ADMITTED,
        Event.HOLD_INDIGENOUS_MEETINGS,
        Actor.SEA,
        State.ADMITTED,
        "RSEIA art. 86",
        ("indigenous_land_nearby",),
        False,
    ),
)


def transition(state: State, event: Event, actor: Actor, facts: frozenset[str] = frozenset()) -> State | Rejection:
    """One step, as `Seia.step` in Lean: the row matching state, event and actor whose guards all hold.

    `facts` are the case facts the guards name; the caller computes them from the case.
    """
    rows = [t for t in TABLE if t.source is state and t.event is event]
    mine = [t for t in rows if t.actor is actor]
    for t in mine:
        if all(g in facts for g in t.guards):
            return t.target
    if mine:
        missing = ", ".join(sorted(set(mine[0].guards) - facts))
        return Rejection(f"{event.value} in state {state.value} requires: {missing}", mine[0].legal_source)
    if rows:
        allowed = ", ".join(sorted({t.actor.value for t in rows}))
        return Rejection(
            f"{actor.value} may not {event.value} a case in state {state.value}; only {allowed}", rows[0].legal_source
        )
    return Rejection(f"{event.value} is not allowed in state {state.value}", None)
