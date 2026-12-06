# GENERATED from formal/lean (sha256 0ff80c4ad56eb9344d0f4e3ad053cea9f79bb8a7a1f4be9826740f883ce28695) by scripts/gen_fsm.py.
# Do not edit: change the Lean table and run `make gen-fsm` (ADR-0018).
"""The SEIA workflow kernel, generated from the Lean transition table (ADR-0018)."""

from dataclasses import dataclass
from datetime import date, timedelta
from enum import StrEnum


class Actor(StrEnum):
    """Who can fire an event."""

    TITULAR = "titular"
    SEA = "sea"
    SMA = "sma"
    OAECA = "oaeca"
    CITIZEN = "citizen"
    COURT = "court"
    MINISTERS = "ministers"
    CLOCK = "clock"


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
    AWAITING_PERMIT = "awaiting_permit"
    DELAY_DENOUNCED = "delay_denounced"
    RCA_FAVOURABLE = "rca_favourable"
    RCA_UNFAVOURABLE = "rca_unfavourable"
    RECLAMACION_ON_FAVOURABLE = "reclamacion_on_favourable"
    RECLAMACION_ON_UNFAVOURABLE = "reclamacion_on_unfavourable"
    DECIDED_ON_FAVOURABLE = "decided_on_favourable"
    DECIDED_ON_UNFAVOURABLE = "decided_on_unfavourable"
    TRIBUNAL_ON_FAVOURABLE = "tribunal_on_favourable"
    TRIBUNAL_ON_UNFAVOURABLE = "tribunal_on_unfavourable"
    SENTENCED_ON_FAVOURABLE = "sentenced_on_favourable"
    SENTENCED_ON_UNFAVOURABLE = "sentenced_on_unfavourable"
    ANNULLED_ON_FAVOURABLE = "annulled_on_favourable"
    ANNULLED_ON_UNFAVOURABLE = "annulled_on_unfavourable"
    CASSATION_ON_FAVOURABLE = "cassation_on_favourable"
    CASSATION_ON_UNFAVOURABLE = "cassation_on_unfavourable"
    CASSATION_ON_ANNULMENT_FAVOURABLE = "cassation_on_annulment_favourable"
    CASSATION_ON_ANNULMENT_UNFAVOURABLE = "cassation_on_annulment_unfavourable"
    REVERSED_TO_FAVOURABLE = "reversed_to_favourable"
    REVERSED_TO_UNFAVOURABLE = "reversed_to_unfavourable"
    RCA_FIRM_UNFAVOURABLE = "rca_firm_unfavourable"
    RCA_FIRM_FAVOURABLE = "rca_firm_favourable"
    DEEMED_APPROVED = "deemed_approved"
    EXECUTING = "executing"
    LAPSE_VERIFIED = "lapse_verified"
    RCA_LAPSED = "rca_lapsed"
    REVISION_UNDERWAY = "revision_underway"
    PROVISIONALLY_SUSPENDED = "provisionally_suspended"
    SANCTION_PROCEDURE = "sanction_procedure"
    PROGRAMME_FILED = "programme_filed"
    PROGRAMME_RUNNING = "programme_running"
    SANCTION_IMPOSED = "sanction_imposed"
    SANCTION_CHALLENGED = "sanction_challenged"
    CLOSURE_IN_CONSULTA = "closure_in_consulta"
    REVOCATION_IN_CONSULTA = "revocation_in_consulta"
    RCA_REVOKED = "rca_revoked"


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
    VISA_ICE = "visa_ice"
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
    REQUIRE_SECTORAL_PERMIT = "require_sectoral_permit"
    ISSUE_REQUIRED_PERMIT = "issue_required_permit"
    PERMIT_DEEMED_GRANTED = "permit_deemed_granted"
    PROCEED_WITHOUT_PRONOUNCEMENT = "proceed_without_pronouncement"
    QUALIFY_FAVOURABLY = "qualify_favourably"
    QUALIFY_WITH_CONDITIONS = "qualify_with_conditions"
    QUALIFY_UNFAVOURABLY = "qualify_unfavourably"
    DENOUNCE_DELAY = "denounce_delay"
    CERTIFY_DEEMED_APPROVAL = "certify_deemed_approval"
    GRANT_PAS_ENVIRONMENTAL = "grant_pas_environmental"
    GRANT_PAS_MIXED = "grant_pas_mixed"
    DENY_RELATED_PERMITS = "deny_related_permits"
    FILE_RECLAMACION = "file_reclamacion"
    BECOMES_FIRM = "becomes_firm"
    REJECT_RECLAMACION = "reject_reclamacion"
    UPHOLD_RECLAMACION_MODIFYING = "uphold_reclamacion_modifying"
    UPHOLD_RECLAMACION_REVERSING = "uphold_reclamacion_reversing"
    DEEMED_REJECTION = "deemed_rejection"
    SUE_IN_TRIBUNAL = "sue_in_tribunal"
    TRIBUNAL_CONFIRMS = "tribunal_confirms"
    TRIBUNAL_ANNULS = "tribunal_annuls"
    GRANT_INJUNCTION = "grant_injunction"
    APPEAL_INTERLOCUTORY = "appeal_interlocutory"
    FILE_CASACION = "file_casacion"
    SUPREME_COURT_REJECTS_CASACION = "supreme_court_rejects_casacion"
    SUPREME_COURT_UPHOLDS_CASACION = "supreme_court_upholds_casacion"
    FILE_ANEW = "file_anew"
    COURT_OF_APPEALS_RULES = "court_of_appeals_rules"
    REOPEN_AFTER_ANNULMENT = "reopen_after_annulment"
    REPORT_EXECUTION_START = "report_execution_start"
    REQUIRE_LAPSE_DECLARATION = "require_lapse_declaration"
    DECLARE_LAPSE = "declare_lapse"
    REQUEST_REVISION = "request_revision"
    DECIDE_REVISION = "decide_revision"
    INSPECT = "inspect"
    ORDER_PROVISIONAL_SUSPENSION = "order_provisional_suspension"
    LIFT_PROVISIONAL_SUSPENSION = "lift_provisional_suspension"
    FORMULATE_CHARGES = "formulate_charges"
    FILE_COMPLIANCE_PROGRAMME = "file_compliance_programme"
    APPROVE_COMPLIANCE_PROGRAMME = "approve_compliance_programme"
    REJECT_COMPLIANCE_PROGRAMME = "reject_compliance_programme"
    DECLARE_PROGRAMME_MET = "declare_programme_met"
    DECLARE_PROGRAMME_BREACHED = "declare_programme_breached"
    IMPOSE_WARNING_OR_FINE = "impose_warning_or_fine"
    ORDER_CLOSURE = "order_closure"
    REVOKE_RCA = "revoke_rca"
    CONSULTA_APPROVES = "consulta_approves"
    CONSULTA_REJECTS = "consulta_rejects"
    CLAIM_AGAINST_SMA = "claim_against_sma"
    PAY_FINE_WITH_DISCOUNT = "pay_fine_with_discount"
    TRIBUNAL_UPHOLDS_SANCTION = "tribunal_upholds_sanction"
    TRIBUNAL_ANNULS_SANCTION = "tribunal_annuls_sanction"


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
    sets: tuple[str, ...]
    clears: tuple[str, ...]


@dataclass(frozen=True)
class Rejection:
    """Why a step is not allowed, and the rule that says so (None: no rule has this event here)."""

    reason: str
    legal_source: str | None


TERMINAL: frozenset[State] = frozenset(
    {State.INADMISSIBLE, State.RETURNED, State.WITHDRAWN, State.RCA_LAPSED, State.RCA_REVOKED}
)
"""Dead ends: no event moves the case on."""

CLOCK_STOPPED: frozenset[State] = frozenset({State.AWAITING_ADENDA, State.NEW_PARTICIPATION_ROUND})
"""States in which the legal clock does not run."""

KERNEL_SHA256: str = "0ff80c4ad56eb9344d0f4e3ad053cea9f79bb8a7a1f4be9826740f883ce28695"
"""The sha256 of the Lean sources this file was generated from; filled in by scripts/gen_fsm.py."""

TABLE: tuple[Transition, ...] = (
    Transition(
        State.IDEA,
        Event.REQUEST_PERTINENCIA,
        Actor.TITULAR,
        State.PERTINENCIA_REQUESTED,
        "RSEIA art. 26",
        (),
        False,
        (),
        (),
    ),
    Transition(
        State.PERTINENCIA_REQUESTED,
        Event.PERTINENCIA_MUST_ENTER,
        Actor.SEA,
        State.TO_BE_FILED,
        "RSEIA art. 26",
        (),
        False,
        (),
        (),
    ),
    Transition(
        State.PERTINENCIA_REQUESTED,
        Event.PERTINENCIA_NEED_NOT_ENTER,
        Actor.SEA,
        State.NOT_REQUIRED,
        "RSEIA art. 26",
        (),
        False,
        (),
        (),
    ),
    Transition(
        State.IDEA,
        Event.ASSESS_LISTED,
        Actor.TITULAR,
        State.TO_BE_FILED,
        "Ley 19.300 art. 10; RSEIA arts. 2 g, 3",
        (),
        False,
        (),
        (),
    ),
    Transition(
        State.IDEA,
        Event.ASSESS_NOT_LISTED,
        Actor.TITULAR,
        State.NOT_REQUIRED,
        "Ley 19.300 art. 10; RSEIA art. 3",
        (),
        False,
        (),
        (),
    ),
    Transition(
        State.NOT_REQUIRED,
        Event.ENTER_VOLUNTARILY,
        Actor.TITULAR,
        State.TO_BE_FILED,
        "Ley 19.300 art. 9",
        (),
        False,
        (),
        (),
    ),
    Transition(
        State.OUTSIDE_SEIA,
        Event.ENTER_VOLUNTARILY,
        Actor.TITULAR,
        State.TO_BE_FILED,
        "Ley 19.300 art. 9",
        (),
        False,
        (),
        (),
    ),
    Transition(
        State.NOT_REQUIRED,
        Event.STAY_OUTSIDE,
        Actor.TITULAR,
        State.OUTSIDE_SEIA,
        "Ley 19.300 art. 9",
        (),
        False,
        (),
        (),
    ),
    Transition(
        State.TO_BE_FILED,
        Event.FILE_DIA,
        Actor.TITULAR,
        State.FILED,
        "Ley 19.300 arts. 11, 18; RSEIA arts. 19, 107",
        ("no_art_11_effect",),
        False,
        (),
        (),
    ),
    Transition(
        State.TO_BE_FILED,
        Event.FILE_EIA,
        Actor.TITULAR,
        State.FILED,
        "Ley 19.300 art. 11; RSEIA arts. 18, 107",
        (),
        False,
        (),
        (),
    ),
    Transition(
        State.IDEA, Event.SMA_REQUIRES_ENTRY, Actor.SMA, State.TO_BE_FILED, "LOSMA art. 3 i-k", (), False, (), ()
    ),
    Transition(
        State.PERTINENCIA_REQUESTED,
        Event.SMA_REQUIRES_ENTRY,
        Actor.SMA,
        State.TO_BE_FILED,
        "LOSMA art. 3 i-k",
        (),
        False,
        (),
        (),
    ),
    Transition(
        State.NOT_REQUIRED,
        Event.SMA_REQUIRES_ENTRY,
        Actor.SMA,
        State.TO_BE_FILED,
        "LOSMA art. 3 i-k",
        (),
        False,
        (),
        (),
    ),
    Transition(
        State.OUTSIDE_SEIA,
        Event.SMA_REQUIRES_ENTRY,
        Actor.SMA,
        State.TO_BE_FILED,
        "LOSMA art. 3 i-k",
        (),
        False,
        (),
        (),
    ),
    Transition(
        State.IDEA,
        Event.COMPLIANCE_PROGRAMME_SENDS_IN,
        Actor.SMA,
        State.TO_BE_FILED,
        "LOSMA art. 42 (compliance programme)",
        (),
        True,
        (),
        (),
    ),
    Transition(
        State.PERTINENCIA_REQUESTED,
        Event.COMPLIANCE_PROGRAMME_SENDS_IN,
        Actor.SMA,
        State.TO_BE_FILED,
        "LOSMA art. 42 (compliance programme)",
        (),
        True,
        (),
        (),
    ),
    Transition(
        State.NOT_REQUIRED,
        Event.COMPLIANCE_PROGRAMME_SENDS_IN,
        Actor.SMA,
        State.TO_BE_FILED,
        "LOSMA art. 42 (compliance programme)",
        (),
        True,
        (),
        (),
    ),
    Transition(
        State.OUTSIDE_SEIA,
        Event.COMPLIANCE_PROGRAMME_SENDS_IN,
        Actor.SMA,
        State.TO_BE_FILED,
        "LOSMA art. 42 (compliance programme)",
        (),
        True,
        (),
        (),
    ),
    Transition(
        State.IDEA,
        Event.COURT_ORDERS_ENTRY,
        Actor.COURT,
        State.TO_BE_FILED,
        "court ruling (process-map.md, phase 0)",
        (),
        True,
        (),
        (),
    ),
    Transition(
        State.PERTINENCIA_REQUESTED,
        Event.COURT_ORDERS_ENTRY,
        Actor.COURT,
        State.TO_BE_FILED,
        "court ruling (process-map.md, phase 0)",
        (),
        True,
        (),
        (),
    ),
    Transition(
        State.NOT_REQUIRED,
        Event.COURT_ORDERS_ENTRY,
        Actor.COURT,
        State.TO_BE_FILED,
        "court ruling (process-map.md, phase 0)",
        (),
        True,
        (),
        (),
    ),
    Transition(
        State.OUTSIDE_SEIA,
        Event.COURT_ORDERS_ENTRY,
        Actor.COURT,
        State.TO_BE_FILED,
        "court ruling (process-map.md, phase 0)",
        (),
        True,
        (),
        (),
    ),
    Transition(State.FILED, Event.ADMIT, Actor.SEA, State.ADMITTED, "RSEIA art. 31", (), False, (), ()),
    Transition(
        State.FILED, Event.DECLARE_INADMISSIBLE, Actor.SEA, State.INADMISSIBLE, "RSEIA art. 31", (), False, (), ()
    ),
    Transition(
        State.ADMITTED, Event.ISSUE_ICSARA, Actor.SEA, State.AWAITING_ADENDA, "RSEIA arts. 38, 50", (), False, (), ()
    ),
    Transition(
        State.ADENDA_REVIEW,
        Event.ISSUE_ICSARA,
        Actor.SEA,
        State.AWAITING_ADENDA,
        "RSEIA arts. 41, 43, 53",
        ("icsara_rounds_left",),
        False,
        (),
        (),
    ),
    Transition(
        State.AWAITING_ADENDA,
        Event.FILE_ADENDA,
        Actor.TITULAR,
        State.ADENDA_REVIEW,
        "RSEIA arts. 38, 41, 50, 53",
        (),
        False,
        (),
        (),
    ),
    Transition(
        State.AWAITING_ADENDA,
        Event.ADENDA_LAPSED,
        Actor.SEA,
        State.ICE_ISSUED,
        "RSEIA arts. 37, 41, 43, 53-55",
        ("adenda_deadline_lapsed", "participation_closed"),
        False,
        (),
        (),
    ),
    Transition(
        State.ADENDA_REVIEW,
        Event.OPEN_NEW_PARTICIPATION_ROUND,
        Actor.SEA,
        State.NEW_PARTICIPATION_ROUND,
        "Ley 19.300 arts. 29, 30 bis; RSEIA arts. 92, 96",
        ("adenda_substantive", "new_round_due"),
        False,
        (),
        ("participation_closed",),
    ),
    Transition(
        State.NEW_PARTICIPATION_ROUND,
        Event.CLOSE_NEW_PARTICIPATION_ROUND,
        Actor.SEA,
        State.ADENDA_REVIEW,
        "RSEIA arts. 92, 96",
        (),
        False,
        ("participation_closed",),
        (),
    ),
    Transition(
        State.ADMITTED,
        Event.ISSUE_ICE,
        Actor.SEA,
        State.ICE_ISSUED,
        "RSEIA arts. 44, 56",
        ("participation_closed",),
        False,
        (),
        (),
    ),
    Transition(
        State.ADENDA_REVIEW,
        Event.ISSUE_ICE,
        Actor.SEA,
        State.ICE_ISSUED,
        "RSEIA arts. 44, 56",
        ("participation_closed",),
        False,
        (),
        (),
    ),
    Transition(
        State.ADMITTED,
        Event.TERMINATE_EARLY,
        Actor.SEA,
        State.EARLY_TERMINATED,
        "Ley 19.300 arts. 15 bis, 18 bis; RSEIA arts. 36, 48",
        ("within_early_termination_window",),
        False,
        (),
        (),
    ),
    Transition(
        State.EARLY_TERMINATED,
        Event.FILE_REPOSICION,
        Actor.TITULAR,
        State.REPOSICION_PENDING,
        "Ley 19.300 arts. 15 bis, 18 bis",
        (),
        False,
        (),
        (),
    ),
    Transition(
        State.EARLY_TERMINATED,
        Event.TERMINATION_FIRM,
        Actor.SEA,
        State.RETURNED,
        "Ley 19.300 arts. 15 bis, 18 bis",
        ("reposicion_period_lapsed",),
        True,
        (),
        (),
    ),
    Transition(
        State.REPOSICION_PENDING,
        Event.UPHOLD_REPOSICION,
        Actor.SEA,
        State.ADMITTED,
        "Ley 19.300 arts. 15 bis, 18 bis",
        (),
        False,
        (),
        (),
    ),
    Transition(
        State.REPOSICION_PENDING,
        Event.REJECT_REPOSICION,
        Actor.SEA,
        State.RETURNED,
        "Ley 19.300 arts. 15 bis, 18 bis",
        (),
        False,
        (),
        (),
    ),
    Transition(State.FILED, Event.WITHDRAW, Actor.TITULAR, State.WITHDRAWN, "Ley 19.880 art. 42", (), False, (), ()),
    Transition(
        State.EARLY_TERMINATED, Event.WITHDRAW, Actor.TITULAR, State.WITHDRAWN, "Ley 19.880 art. 42", (), False, (), ()
    ),
    Transition(
        State.REPOSICION_PENDING,
        Event.WITHDRAW,
        Actor.TITULAR,
        State.WITHDRAWN,
        "Ley 19.880 art. 42",
        (),
        False,
        (),
        (),
    ),
    Transition(State.ADMITTED, Event.WITHDRAW, Actor.TITULAR, State.WITHDRAWN, "Ley 19.880 art. 42", (), False, (), ()),
    Transition(
        State.AWAITING_ADENDA, Event.WITHDRAW, Actor.TITULAR, State.WITHDRAWN, "Ley 19.880 art. 42", (), False, (), ()
    ),
    Transition(
        State.ADENDA_REVIEW, Event.WITHDRAW, Actor.TITULAR, State.WITHDRAWN, "Ley 19.880 art. 42", (), False, (), ()
    ),
    Transition(
        State.NEW_PARTICIPATION_ROUND,
        Event.WITHDRAW,
        Actor.TITULAR,
        State.WITHDRAWN,
        "Ley 19.880 art. 42",
        (),
        False,
        (),
        (),
    ),
    Transition(
        State.FILED, Event.REQUEST_URGENCY, Actor.TITULAR, State.FILED, "RSEIA art. 67", ("is_eia",), False, (), ()
    ),
    Transition(
        State.FILED,
        Event.DECLARE_SPECIAL_REGIME,
        Actor.TITULAR,
        State.FILED,
        "Ley 19.300 art. 25 septies",
        (),
        False,
        (),
        (),
    ),
    Transition(
        State.ADMITTED,
        Event.PUBLISH_EXTRACT,
        Actor.TITULAR,
        State.ADMITTED,
        "Ley 19.300 art. 28; RSEIA arts. 32, 88",
        ("is_eia",),
        False,
        (),
        (),
    ),
    Transition(
        State.AWAITING_ADENDA,
        Event.PUBLISH_EXTRACT,
        Actor.TITULAR,
        State.AWAITING_ADENDA,
        "Ley 19.300 art. 28; RSEIA arts. 32, 88",
        ("is_eia",),
        False,
        (),
        (),
    ),
    Transition(
        State.ADENDA_REVIEW,
        Event.PUBLISH_EXTRACT,
        Actor.TITULAR,
        State.ADENDA_REVIEW,
        "Ley 19.300 art. 28; RSEIA arts. 32, 88",
        ("is_eia",),
        False,
        (),
        (),
    ),
    Transition(
        State.NEW_PARTICIPATION_ROUND,
        Event.PUBLISH_EXTRACT,
        Actor.TITULAR,
        State.NEW_PARTICIPATION_ROUND,
        "Ley 19.300 art. 28; RSEIA arts. 32, 88",
        ("is_eia",),
        False,
        (),
        (),
    ),
    Transition(
        State.ADMITTED,
        Event.PUBLISH_DIA_LIST,
        Actor.SEA,
        State.ADMITTED,
        "Ley 19.300 art. 30",
        ("is_dia",),
        True,
        (),
        (),
    ),
    Transition(
        State.AWAITING_ADENDA,
        Event.PUBLISH_DIA_LIST,
        Actor.SEA,
        State.AWAITING_ADENDA,
        "Ley 19.300 art. 30",
        ("is_dia",),
        True,
        (),
        (),
    ),
    Transition(
        State.ADENDA_REVIEW,
        Event.PUBLISH_DIA_LIST,
        Actor.SEA,
        State.ADENDA_REVIEW,
        "Ley 19.300 art. 30",
        ("is_dia",),
        True,
        (),
        (),
    ),
    Transition(
        State.NEW_PARTICIPATION_ROUND,
        Event.PUBLISH_DIA_LIST,
        Actor.SEA,
        State.NEW_PARTICIPATION_ROUND,
        "Ley 19.300 art. 30",
        ("is_dia",),
        True,
        (),
        (),
    ),
    Transition(
        State.ADMITTED,
        Event.PUBLISH_RADIO_NOTICES,
        Actor.TITULAR,
        State.ADMITTED,
        "Ley 19.300 art. 30 ter",
        (),
        False,
        (),
        (),
    ),
    Transition(
        State.AWAITING_ADENDA,
        Event.PUBLISH_RADIO_NOTICES,
        Actor.TITULAR,
        State.AWAITING_ADENDA,
        "Ley 19.300 art. 30 ter",
        (),
        False,
        (),
        (),
    ),
    Transition(
        State.ADENDA_REVIEW,
        Event.PUBLISH_RADIO_NOTICES,
        Actor.TITULAR,
        State.ADENDA_REVIEW,
        "Ley 19.300 art. 30 ter",
        (),
        False,
        (),
        (),
    ),
    Transition(
        State.NEW_PARTICIPATION_ROUND,
        Event.PUBLISH_RADIO_NOTICES,
        Actor.TITULAR,
        State.NEW_PARTICIPATION_ROUND,
        "Ley 19.300 art. 30 ter",
        (),
        False,
        (),
        (),
    ),
    Transition(
        State.ADMITTED,
        Event.AGENCY_REPORT,
        Actor.OAECA,
        State.ADMITTED,
        "Ley 19.300 art. 9; RSEIA arts. 35, 40, 47, 52",
        (),
        False,
        (),
        (),
    ),
    Transition(
        State.ADENDA_REVIEW,
        Event.AGENCY_REPORT,
        Actor.OAECA,
        State.ADENDA_REVIEW,
        "Ley 19.300 art. 9; RSEIA arts. 35, 40, 47, 52",
        (),
        False,
        (),
        (),
    ),
    Transition(
        State.AWAITING_ADENDA,
        Event.AGENCY_REPORT,
        Actor.OAECA,
        State.AWAITING_ADENDA,
        "Ley 19.300 art. 9; RSEIA arts. 35, 47 (the norms are silent on this state)",
        (),
        True,
        (),
        (),
    ),
    Transition(
        State.NEW_PARTICIPATION_ROUND,
        Event.AGENCY_REPORT,
        Actor.OAECA,
        State.NEW_PARTICIPATION_ROUND,
        "Ley 19.300 art. 9; RSEIA arts. 35, 47 (the norms are silent on this state)",
        (),
        True,
        (),
        (),
    ),
    Transition(
        State.FILED,
        Event.NOTIFY_SMA_OF_PAS,
        Actor.OAECA,
        State.FILED,
        "RSEIA art. 109; Ley 19.300 art. 24",
        ("pas_requested",),
        False,
        (),
        (),
    ),
    Transition(
        State.ADMITTED,
        Event.NOTIFY_SMA_OF_PAS,
        Actor.OAECA,
        State.ADMITTED,
        "RSEIA art. 109; Ley 19.300 art. 24",
        ("pas_requested",),
        False,
        (),
        (),
    ),
    Transition(
        State.AWAITING_ADENDA,
        Event.NOTIFY_SMA_OF_PAS,
        Actor.OAECA,
        State.AWAITING_ADENDA,
        "RSEIA art. 109; Ley 19.300 art. 24",
        ("pas_requested",),
        False,
        (),
        (),
    ),
    Transition(
        State.ADENDA_REVIEW,
        Event.NOTIFY_SMA_OF_PAS,
        Actor.OAECA,
        State.ADENDA_REVIEW,
        "RSEIA art. 109; Ley 19.300 art. 24",
        ("pas_requested",),
        False,
        (),
        (),
    ),
    Transition(
        State.NEW_PARTICIPATION_ROUND,
        Event.NOTIFY_SMA_OF_PAS,
        Actor.OAECA,
        State.NEW_PARTICIPATION_ROUND,
        "RSEIA art. 109; Ley 19.300 art. 24",
        ("pas_requested",),
        False,
        (),
        (),
    ),
    Transition(
        State.ADMITTED,
        Event.REQUEST_PAC,
        Actor.CITIZEN,
        State.ADMITTED,
        "Ley 19.300 art. 30 bis; RSEIA art. 94",
        ("is_dia",),
        False,
        (),
        (),
    ),
    Transition(
        State.ADMITTED,
        Event.OPEN_PAC,
        Actor.SEA,
        State.ADMITTED,
        "Ley 19.300 arts. 29, 30 bis; RSEIA arts. 90, 94",
        ("pac_due",),
        False,
        (),
        ("participation_closed",),
    ),
    Transition(
        State.ADMITTED,
        Event.CLOSE_PAC,
        Actor.SEA,
        State.ADMITTED,
        "Ley 19.300 arts. 29, 30 bis",
        (),
        False,
        ("participation_closed",),
        (),
    ),
    Transition(
        State.AWAITING_ADENDA,
        Event.CLOSE_PAC,
        Actor.SEA,
        State.AWAITING_ADENDA,
        "Ley 19.300 arts. 29, 30 bis",
        (),
        False,
        ("participation_closed",),
        (),
    ),
    Transition(
        State.ADENDA_REVIEW,
        Event.CLOSE_PAC,
        Actor.SEA,
        State.ADENDA_REVIEW,
        "Ley 19.300 arts. 29, 30 bis",
        (),
        False,
        ("participation_closed",),
        (),
    ),
    Transition(
        State.NEW_PARTICIPATION_ROUND,
        Event.CLOSE_PAC,
        Actor.SEA,
        State.NEW_PARTICIPATION_ROUND,
        "Ley 19.300 arts. 29, 30 bis",
        (),
        False,
        ("participation_closed",),
        (),
    ),
    Transition(
        State.ADMITTED,
        Event.OPEN_PCPI,
        Actor.SEA,
        State.ADMITTED,
        "RSEIA art. 85",
        ("is_eia", "indigenous_directly_affected"),
        False,
        (),
        ("participation_closed",),
    ),
    Transition(
        State.ADMITTED,
        Event.CLOSE_PCPI,
        Actor.SEA,
        State.ADMITTED,
        "RSEIA art. 85",
        (),
        False,
        ("participation_closed",),
        (),
    ),
    Transition(
        State.AWAITING_ADENDA,
        Event.CLOSE_PCPI,
        Actor.SEA,
        State.AWAITING_ADENDA,
        "RSEIA art. 85",
        (),
        False,
        ("participation_closed",),
        (),
    ),
    Transition(
        State.ADENDA_REVIEW,
        Event.CLOSE_PCPI,
        Actor.SEA,
        State.ADENDA_REVIEW,
        "RSEIA art. 85",
        (),
        False,
        ("participation_closed",),
        (),
    ),
    Transition(
        State.NEW_PARTICIPATION_ROUND,
        Event.CLOSE_PCPI,
        Actor.SEA,
        State.NEW_PARTICIPATION_ROUND,
        "RSEIA art. 85",
        (),
        False,
        ("participation_closed",),
        (),
    ),
    Transition(
        State.ADMITTED,
        Event.HOLD_INDIGENOUS_MEETINGS,
        Actor.SEA,
        State.ADMITTED,
        "RSEIA art. 86",
        ("indigenous_land_nearby",),
        False,
        (),
        (),
    ),
    Transition(
        State.ICE_ISSUED,
        Event.QUALIFY_FAVOURABLY,
        Actor.SEA,
        State.RCA_FAVOURABLE,
        "Ley 19.300 art. 9 bis; RSEIA art. 59",
        (),
        False,
        (),
        (),
    ),
    Transition(
        State.DELAY_DENOUNCED,
        Event.QUALIFY_FAVOURABLY,
        Actor.SEA,
        State.RCA_FAVOURABLE,
        "Ley 19.300 art. 9 bis; RSEIA art. 59",
        ("within_5_dias_of_denuncia",),
        False,
        (),
        (),
    ),
    Transition(
        State.ICE_ISSUED,
        Event.QUALIFY_WITH_CONDITIONS,
        Actor.SEA,
        State.RCA_FAVOURABLE,
        "Ley 19.300 art. 9 bis; RSEIA art. 59",
        (),
        False,
        (),
        (),
    ),
    Transition(
        State.DELAY_DENOUNCED,
        Event.QUALIFY_WITH_CONDITIONS,
        Actor.SEA,
        State.RCA_FAVOURABLE,
        "Ley 19.300 art. 9 bis; RSEIA art. 59",
        ("within_5_dias_of_denuncia",),
        False,
        (),
        (),
    ),
    Transition(
        State.ICE_ISSUED,
        Event.QUALIFY_UNFAVOURABLY,
        Actor.SEA,
        State.RCA_UNFAVOURABLE,
        "Ley 19.300 art. 9 bis; RSEIA art. 59",
        (),
        False,
        (),
        (),
    ),
    Transition(
        State.DELAY_DENOUNCED,
        Event.QUALIFY_UNFAVOURABLY,
        Actor.SEA,
        State.RCA_UNFAVOURABLE,
        "Ley 19.300 art. 9 bis; RSEIA art. 59",
        ("within_5_dias_of_denuncia",),
        False,
        (),
        (),
    ),
    Transition(
        State.ICE_ISSUED,
        Event.REQUIRE_SECTORAL_PERMIT,
        Actor.SEA,
        State.AWAITING_PERMIT,
        "Ley 19.300 arts. 15, 18",
        (),
        False,
        (),
        (),
    ),
    Transition(
        State.AWAITING_PERMIT,
        Event.ISSUE_REQUIRED_PERMIT,
        Actor.OAECA,
        State.ICE_ISSUED,
        "Ley 19.300 arts. 15, 18; RSEIA arts. 46, 58",
        (),
        False,
        (),
        (),
    ),
    Transition(
        State.AWAITING_PERMIT,
        Event.PERMIT_DEEMED_GRANTED,
        Actor.CLOCK,
        State.ICE_ISSUED,
        "Ley 19.300 arts. 15, 18; RSEIA arts. 46, 58; Ley 21.770 art. 4 a",
        ("permit_period_lapsed",),
        False,
        (),
        (),
    ),
    Transition(
        State.AWAITING_PERMIT,
        Event.PROCEED_WITHOUT_PRONOUNCEMENT,
        Actor.SEA,
        State.ICE_ISSUED,
        "RSEIA arts. 46, 58",
        ("art_161_pronouncement", "permit_period_lapsed"),
        False,
        (),
        (),
    ),
    Transition(
        State.ICE_ISSUED,
        Event.DENOUNCE_DELAY,
        Actor.TITULAR,
        State.DELAY_DENOUNCED,
        "Ley 19.880 art. 64; Ley 19.300 art. 19 bis",
        ("decision_period_lapsed",),
        False,
        (),
        (),
    ),
    Transition(
        State.DELAY_DENOUNCED,
        Event.CERTIFY_DEEMED_APPROVAL,
        Actor.SEA,
        State.DEEMED_APPROVED,
        "Ley 19.880 art. 64; Ley 19.300 art. 19 bis; RSEIA art. 66",
        ("denuncia_plus_5_dias",),
        False,
        (),
        (),
    ),
    Transition(
        State.ICE_ISSUED, Event.VISA_ICE, Actor.OAECA, State.ICE_ISSUED, "RSEIA art. 44", ("is_eia",), False, (), ()
    ),
    Transition(
        State.AWAITING_PERMIT,
        Event.VISA_ICE,
        Actor.OAECA,
        State.AWAITING_PERMIT,
        "RSEIA art. 44",
        ("is_eia",),
        False,
        (),
        (),
    ),
    Transition(
        State.DELAY_DENOUNCED,
        Event.VISA_ICE,
        Actor.OAECA,
        State.DELAY_DENOUNCED,
        "RSEIA art. 44",
        ("is_eia",),
        False,
        (),
        (),
    ),
    Transition(
        State.ICE_ISSUED, Event.WITHDRAW, Actor.TITULAR, State.WITHDRAWN, "Ley 19.880 art. 42", (), False, (), ()
    ),
    Transition(
        State.AWAITING_PERMIT, Event.WITHDRAW, Actor.TITULAR, State.WITHDRAWN, "Ley 19.880 art. 42", (), False, (), ()
    ),
    Transition(
        State.DELAY_DENOUNCED, Event.WITHDRAW, Actor.TITULAR, State.WITHDRAWN, "Ley 19.880 art. 42", (), False, (), ()
    ),
    Transition(
        State.RCA_FAVOURABLE,
        Event.GRANT_PAS_ENVIRONMENTAL,
        Actor.OAECA,
        State.RCA_FAVOURABLE,
        "Ley 21.770 art. 4 a; RSEIA art. 108",
        ("pas_requested", "pas_environmental_only", "rca_not_suspended"),
        False,
        (),
        (),
    ),
    Transition(
        State.RCA_FAVOURABLE,
        Event.GRANT_PAS_MIXED,
        Actor.OAECA,
        State.RCA_FAVOURABLE,
        "Ley 21.770 art. 4 a; RSEIA art. 108",
        ("pas_requested", "pas_mixed", "rca_not_suspended"),
        False,
        (),
        (),
    ),
    Transition(
        State.RECLAMACION_ON_FAVOURABLE,
        Event.GRANT_PAS_ENVIRONMENTAL,
        Actor.OAECA,
        State.RECLAMACION_ON_FAVOURABLE,
        "Ley 21.770 art. 4 a; RSEIA art. 108",
        ("pas_requested", "pas_environmental_only", "rca_not_suspended"),
        False,
        (),
        (),
    ),
    Transition(
        State.RECLAMACION_ON_FAVOURABLE,
        Event.GRANT_PAS_MIXED,
        Actor.OAECA,
        State.RECLAMACION_ON_FAVOURABLE,
        "Ley 21.770 art. 4 a; RSEIA art. 108",
        ("pas_requested", "pas_mixed", "rca_not_suspended"),
        False,
        (),
        (),
    ),
    Transition(
        State.DECIDED_ON_FAVOURABLE,
        Event.GRANT_PAS_ENVIRONMENTAL,
        Actor.OAECA,
        State.DECIDED_ON_FAVOURABLE,
        "Ley 21.770 art. 4 a; RSEIA art. 108",
        ("pas_requested", "pas_environmental_only", "rca_not_suspended"),
        False,
        (),
        (),
    ),
    Transition(
        State.DECIDED_ON_FAVOURABLE,
        Event.GRANT_PAS_MIXED,
        Actor.OAECA,
        State.DECIDED_ON_FAVOURABLE,
        "Ley 21.770 art. 4 a; RSEIA art. 108",
        ("pas_requested", "pas_mixed", "rca_not_suspended"),
        False,
        (),
        (),
    ),
    Transition(
        State.TRIBUNAL_ON_FAVOURABLE,
        Event.GRANT_PAS_ENVIRONMENTAL,
        Actor.OAECA,
        State.TRIBUNAL_ON_FAVOURABLE,
        "Ley 21.770 art. 4 a; RSEIA art. 108",
        ("pas_requested", "pas_environmental_only", "rca_not_suspended", "reversal_in_effect"),
        False,
        (),
        (),
    ),
    Transition(
        State.TRIBUNAL_ON_FAVOURABLE,
        Event.GRANT_PAS_MIXED,
        Actor.OAECA,
        State.TRIBUNAL_ON_FAVOURABLE,
        "Ley 21.770 art. 4 a; RSEIA art. 108",
        ("pas_requested", "pas_mixed", "rca_not_suspended", "reversal_in_effect"),
        False,
        (),
        (),
    ),
    Transition(
        State.SENTENCED_ON_FAVOURABLE,
        Event.GRANT_PAS_ENVIRONMENTAL,
        Actor.OAECA,
        State.SENTENCED_ON_FAVOURABLE,
        "Ley 21.770 art. 4 a; RSEIA art. 108",
        ("pas_requested", "pas_environmental_only", "rca_not_suspended", "reversal_in_effect"),
        False,
        (),
        (),
    ),
    Transition(
        State.SENTENCED_ON_FAVOURABLE,
        Event.GRANT_PAS_MIXED,
        Actor.OAECA,
        State.SENTENCED_ON_FAVOURABLE,
        "Ley 21.770 art. 4 a; RSEIA art. 108",
        ("pas_requested", "pas_mixed", "rca_not_suspended", "reversal_in_effect"),
        False,
        (),
        (),
    ),
    Transition(
        State.CASSATION_ON_FAVOURABLE,
        Event.GRANT_PAS_ENVIRONMENTAL,
        Actor.OAECA,
        State.CASSATION_ON_FAVOURABLE,
        "Ley 21.770 art. 4 a; RSEIA art. 108",
        ("pas_requested", "pas_environmental_only", "rca_not_suspended", "reversal_in_effect"),
        False,
        (),
        (),
    ),
    Transition(
        State.CASSATION_ON_FAVOURABLE,
        Event.GRANT_PAS_MIXED,
        Actor.OAECA,
        State.CASSATION_ON_FAVOURABLE,
        "Ley 21.770 art. 4 a; RSEIA art. 108",
        ("pas_requested", "pas_mixed", "rca_not_suspended", "reversal_in_effect"),
        False,
        (),
        (),
    ),
    Transition(
        State.RCA_FIRM_FAVOURABLE,
        Event.GRANT_PAS_ENVIRONMENTAL,
        Actor.OAECA,
        State.RCA_FIRM_FAVOURABLE,
        "Ley 21.770 art. 4 a; RSEIA art. 108",
        ("pas_requested", "pas_environmental_only", "rca_not_suspended"),
        False,
        (),
        (),
    ),
    Transition(
        State.RCA_FIRM_FAVOURABLE,
        Event.GRANT_PAS_MIXED,
        Actor.OAECA,
        State.RCA_FIRM_FAVOURABLE,
        "Ley 21.770 art. 4 a; RSEIA art. 108",
        ("pas_requested", "pas_mixed", "rca_not_suspended"),
        False,
        (),
        (),
    ),
    Transition(
        State.DEEMED_APPROVED,
        Event.GRANT_PAS_ENVIRONMENTAL,
        Actor.OAECA,
        State.DEEMED_APPROVED,
        "Ley 21.770 art. 4 a; RSEIA art. 108",
        ("pas_requested", "pas_environmental_only", "rca_not_suspended"),
        False,
        (),
        (),
    ),
    Transition(
        State.DEEMED_APPROVED,
        Event.GRANT_PAS_MIXED,
        Actor.OAECA,
        State.DEEMED_APPROVED,
        "Ley 21.770 art. 4 a; RSEIA art. 108",
        ("pas_requested", "pas_mixed", "rca_not_suspended"),
        False,
        (),
        (),
    ),
    Transition(
        State.EXECUTING,
        Event.GRANT_PAS_ENVIRONMENTAL,
        Actor.OAECA,
        State.EXECUTING,
        "Ley 21.770 art. 4 a; RSEIA art. 108",
        ("pas_requested", "pas_environmental_only", "rca_not_suspended"),
        False,
        (),
        (),
    ),
    Transition(
        State.EXECUTING,
        Event.GRANT_PAS_MIXED,
        Actor.OAECA,
        State.EXECUTING,
        "Ley 21.770 art. 4 a; RSEIA art. 108",
        ("pas_requested", "pas_mixed", "rca_not_suspended"),
        False,
        (),
        (),
    ),
    Transition(
        State.RCA_UNFAVOURABLE,
        Event.DENY_RELATED_PERMITS,
        Actor.OAECA,
        State.RCA_UNFAVOURABLE,
        "Ley 19.300 art. 24; RSEIA art. 108",
        ("rca_not_suspended",),
        False,
        (),
        (),
    ),
    Transition(
        State.RECLAMACION_ON_UNFAVOURABLE,
        Event.DENY_RELATED_PERMITS,
        Actor.OAECA,
        State.RECLAMACION_ON_UNFAVOURABLE,
        "Ley 19.300 art. 24; RSEIA art. 108",
        ("rca_not_suspended",),
        False,
        (),
        (),
    ),
    Transition(
        State.DECIDED_ON_UNFAVOURABLE,
        Event.DENY_RELATED_PERMITS,
        Actor.OAECA,
        State.DECIDED_ON_UNFAVOURABLE,
        "Ley 19.300 art. 24; RSEIA art. 108",
        ("rca_not_suspended",),
        False,
        (),
        (),
    ),
    Transition(
        State.TRIBUNAL_ON_UNFAVOURABLE,
        Event.DENY_RELATED_PERMITS,
        Actor.OAECA,
        State.TRIBUNAL_ON_UNFAVOURABLE,
        "Ley 19.300 art. 24; RSEIA art. 108",
        ("rca_not_suspended", "reversal_in_effect"),
        False,
        (),
        (),
    ),
    Transition(
        State.SENTENCED_ON_UNFAVOURABLE,
        Event.DENY_RELATED_PERMITS,
        Actor.OAECA,
        State.SENTENCED_ON_UNFAVOURABLE,
        "Ley 19.300 art. 24; RSEIA art. 108",
        ("rca_not_suspended", "reversal_in_effect"),
        False,
        (),
        (),
    ),
    Transition(
        State.CASSATION_ON_UNFAVOURABLE,
        Event.DENY_RELATED_PERMITS,
        Actor.OAECA,
        State.CASSATION_ON_UNFAVOURABLE,
        "Ley 19.300 art. 24; RSEIA art. 108",
        ("rca_not_suspended", "reversal_in_effect"),
        False,
        (),
        (),
    ),
    Transition(
        State.RCA_FIRM_UNFAVOURABLE,
        Event.DENY_RELATED_PERMITS,
        Actor.OAECA,
        State.RCA_FIRM_UNFAVOURABLE,
        "Ley 19.300 art. 24; RSEIA art. 108",
        ("rca_not_suspended",),
        False,
        (),
        (),
    ),
    Transition(
        State.RCA_FAVOURABLE,
        Event.FILE_RECLAMACION,
        Actor.TITULAR,
        State.RECLAMACION_ON_FAVOURABLE,
        "Ley 19.300 arts. 20, 29, 30 bis (Ley 21.850)",
        ("within_reclamacion_period",),
        False,
        (),
        (),
    ),
    Transition(
        State.RCA_FAVOURABLE,
        Event.FILE_RECLAMACION,
        Actor.CITIZEN,
        State.RECLAMACION_ON_FAVOURABLE,
        "Ley 19.300 arts. 20, 29, 30 bis (Ley 21.850)",
        ("within_reclamacion_period", "actor_has_standing"),
        False,
        (),
        (),
    ),
    Transition(
        State.RECLAMACION_ON_FAVOURABLE,
        Event.FILE_RECLAMACION,
        Actor.TITULAR,
        State.RECLAMACION_ON_FAVOURABLE,
        "Ley 19.300 art. 20 d (Ley 21.850)",
        ("within_reclamacion_period",),
        False,
        (),
        (),
    ),
    Transition(
        State.RECLAMACION_ON_FAVOURABLE,
        Event.FILE_RECLAMACION,
        Actor.CITIZEN,
        State.RECLAMACION_ON_FAVOURABLE,
        "Ley 19.300 art. 20 d (Ley 21.850)",
        ("within_reclamacion_period", "actor_has_standing"),
        False,
        (),
        (),
    ),
    Transition(
        State.RCA_FAVOURABLE,
        Event.BECOMES_FIRM,
        Actor.CLOCK,
        State.RCA_FIRM_FAVOURABLE,
        "Ley 19.300 arts. 20, 25",
        ("reclamacion_period_lapsed",),
        False,
        (),
        (),
    ),
    Transition(
        State.RECLAMACION_ON_FAVOURABLE,
        Event.REJECT_RECLAMACION,
        Actor.SEA,
        State.DECIDED_ON_FAVOURABLE,
        "Ley 19.300 art. 20 (Ley 21.850)",
        ("is_dia",),
        False,
        (),
        (),
    ),
    Transition(
        State.RECLAMACION_ON_FAVOURABLE,
        Event.REJECT_RECLAMACION,
        Actor.MINISTERS,
        State.DECIDED_ON_FAVOURABLE,
        "Ley 19.300 art. 20 (Ley 21.850)",
        ("is_eia",),
        False,
        (),
        (),
    ),
    Transition(
        State.RECLAMACION_ON_FAVOURABLE,
        Event.UPHOLD_RECLAMACION_MODIFYING,
        Actor.SEA,
        State.DECIDED_ON_FAVOURABLE,
        "Ley 19.300 art. 20 (Ley 21.850)",
        ("is_dia",),
        False,
        (),
        (),
    ),
    Transition(
        State.RECLAMACION_ON_FAVOURABLE,
        Event.UPHOLD_RECLAMACION_MODIFYING,
        Actor.MINISTERS,
        State.DECIDED_ON_FAVOURABLE,
        "Ley 19.300 art. 20 (Ley 21.850)",
        ("is_eia",),
        False,
        (),
        (),
    ),
    Transition(
        State.RECLAMACION_ON_FAVOURABLE,
        Event.UPHOLD_RECLAMACION_REVERSING,
        Actor.SEA,
        State.REVERSED_TO_UNFAVOURABLE,
        "Ley 19.300 art. 20 (Ley 21.850)",
        ("is_dia",),
        False,
        (),
        (),
    ),
    Transition(
        State.RECLAMACION_ON_FAVOURABLE,
        Event.UPHOLD_RECLAMACION_REVERSING,
        Actor.MINISTERS,
        State.REVERSED_TO_UNFAVOURABLE,
        "Ley 19.300 art. 20 (Ley 21.850)",
        ("is_eia",),
        False,
        (),
        (),
    ),
    Transition(
        State.RECLAMACION_ON_FAVOURABLE,
        Event.DEEMED_REJECTION,
        Actor.CLOCK,
        State.DECIDED_ON_FAVOURABLE,
        "Ley 19.300 art. 20 g (Ley 21.850)",
        ("decision_period_lapsed", "decision_requested"),
        False,
        (),
        (),
    ),
    Transition(
        State.DECIDED_ON_FAVOURABLE,
        Event.SUE_IN_TRIBUNAL,
        Actor.TITULAR,
        State.TRIBUNAL_ON_FAVOURABLE,
        "Ley 19.300 art. 20 e; Ley 20.600 arts. 17 N° 5, 6, 18 N° 5",
        ("actor_filed_reclamacion", "within_court_period"),
        False,
        (),
        (),
    ),
    Transition(
        State.DECIDED_ON_FAVOURABLE,
        Event.SUE_IN_TRIBUNAL,
        Actor.CITIZEN,
        State.TRIBUNAL_ON_FAVOURABLE,
        "Ley 19.300 art. 20 e; Ley 20.600 arts. 17 N° 5, 6, 18 N° 5",
        ("actor_filed_reclamacion", "within_court_period", "actor_has_standing"),
        False,
        (),
        (),
    ),
    Transition(
        State.DECIDED_ON_FAVOURABLE,
        Event.BECOMES_FIRM,
        Actor.CLOCK,
        State.RCA_FIRM_FAVOURABLE,
        "Ley 19.300 art. 20 e",
        ("court_period_lapsed",),
        False,
        (),
        (),
    ),
    Transition(
        State.REVERSED_TO_FAVOURABLE,
        Event.SUE_IN_TRIBUNAL,
        Actor.TITULAR,
        State.TRIBUNAL_ON_FAVOURABLE,
        "Ley 19.300 art. 20 e; Ley 20.600 arts. 17 N° 5, 6, 18 N° 5",
        ("actor_filed_reclamacion", "within_court_period"),
        False,
        (),
        (),
    ),
    Transition(
        State.REVERSED_TO_FAVOURABLE,
        Event.SUE_IN_TRIBUNAL,
        Actor.CITIZEN,
        State.TRIBUNAL_ON_FAVOURABLE,
        "Ley 19.300 art. 20 e; Ley 20.600 arts. 17 N° 5, 6, 18 N° 5",
        ("actor_filed_reclamacion", "within_court_period", "actor_has_standing"),
        False,
        (),
        (),
    ),
    Transition(
        State.REVERSED_TO_FAVOURABLE,
        Event.BECOMES_FIRM,
        Actor.CLOCK,
        State.RCA_FIRM_FAVOURABLE,
        "Ley 19.300 art. 20 e",
        ("court_period_lapsed",),
        False,
        (),
        (),
    ),
    Transition(
        State.TRIBUNAL_ON_FAVOURABLE,
        Event.TRIBUNAL_CONFIRMS,
        Actor.COURT,
        State.SENTENCED_ON_FAVOURABLE,
        "Ley 20.600 arts. 17 N° 5, 30",
        (),
        False,
        (),
        (),
    ),
    Transition(
        State.TRIBUNAL_ON_FAVOURABLE,
        Event.TRIBUNAL_ANNULS,
        Actor.COURT,
        State.ANNULLED_ON_FAVOURABLE,
        "Ley 20.600 art. 30",
        (),
        False,
        (),
        (),
    ),
    Transition(
        State.TRIBUNAL_ON_FAVOURABLE,
        Event.GRANT_INJUNCTION,
        Actor.COURT,
        State.TRIBUNAL_ON_FAVOURABLE,
        "Ley 20.600 art. 24 (Ley 21.850)",
        ("injunction_within_6_months",),
        False,
        (),
        (),
    ),
    Transition(
        State.TRIBUNAL_ON_FAVOURABLE,
        Event.APPEAL_INTERLOCUTORY,
        Actor.TITULAR,
        State.TRIBUNAL_ON_FAVOURABLE,
        "Ley 20.600 art. 26",
        ("within_interlocutory_period",),
        False,
        (),
        (),
    ),
    Transition(
        State.TRIBUNAL_ON_FAVOURABLE,
        Event.APPEAL_INTERLOCUTORY,
        Actor.CITIZEN,
        State.TRIBUNAL_ON_FAVOURABLE,
        "Ley 20.600 art. 26",
        ("within_interlocutory_period", "actor_has_standing"),
        False,
        (),
        (),
    ),
    Transition(
        State.TRIBUNAL_ON_FAVOURABLE,
        Event.COURT_OF_APPEALS_RULES,
        Actor.COURT,
        State.TRIBUNAL_ON_FAVOURABLE,
        "Ley 20.600 art. 26",
        (),
        False,
        (),
        (),
    ),
    Transition(
        State.SENTENCED_ON_FAVOURABLE,
        Event.FILE_CASACION,
        Actor.TITULAR,
        State.CASSATION_ON_FAVOURABLE,
        "Ley 20.600 art. 26",
        ("within_casacion_period",),
        False,
        (),
        (),
    ),
    Transition(
        State.SENTENCED_ON_FAVOURABLE,
        Event.FILE_CASACION,
        Actor.CITIZEN,
        State.CASSATION_ON_FAVOURABLE,
        "Ley 20.600 art. 26",
        ("within_casacion_period", "actor_has_standing"),
        False,
        (),
        (),
    ),
    Transition(
        State.ANNULLED_ON_FAVOURABLE,
        Event.FILE_CASACION,
        Actor.TITULAR,
        State.CASSATION_ON_ANNULMENT_FAVOURABLE,
        "Ley 20.600 art. 26",
        ("within_casacion_period",),
        False,
        (),
        (),
    ),
    Transition(
        State.ANNULLED_ON_FAVOURABLE,
        Event.FILE_CASACION,
        Actor.CITIZEN,
        State.CASSATION_ON_ANNULMENT_FAVOURABLE,
        "Ley 20.600 art. 26",
        ("within_casacion_period", "actor_has_standing"),
        False,
        (),
        (),
    ),
    Transition(
        State.SENTENCED_ON_FAVOURABLE,
        Event.BECOMES_FIRM,
        Actor.CLOCK,
        State.RCA_FIRM_FAVOURABLE,
        "Ley 20.600 art. 26",
        ("casacion_period_lapsed",),
        True,
        (),
        (),
    ),
    Transition(
        State.CASSATION_ON_FAVOURABLE,
        Event.SUPREME_COURT_REJECTS_CASACION,
        Actor.COURT,
        State.RCA_FIRM_FAVOURABLE,
        "Ley 20.600 art. 26",
        (),
        True,
        (),
        (),
    ),
    Transition(
        State.ANNULLED_ON_FAVOURABLE,
        Event.REOPEN_AFTER_ANNULMENT,
        Actor.SEA,
        State.RECLAMACION_ON_FAVOURABLE,
        "Ley 20.600 arts. 17 N° 5, 30",
        ("casacion_period_lapsed",),
        True,
        (),
        (),
    ),
    Transition(
        State.CASSATION_ON_ANNULMENT_FAVOURABLE,
        Event.SUPREME_COURT_REJECTS_CASACION,
        Actor.COURT,
        State.RECLAMACION_ON_FAVOURABLE,
        "Ley 20.600 arts. 26, 30",
        (),
        True,
        (),
        (),
    ),
    Transition(
        State.CASSATION_ON_FAVOURABLE,
        Event.SUPREME_COURT_UPHOLDS_CASACION,
        Actor.COURT,
        State.TRIBUNAL_ON_FAVOURABLE,
        "Ley 20.600 art. 26",
        (),
        True,
        (),
        (),
    ),
    Transition(
        State.CASSATION_ON_ANNULMENT_FAVOURABLE,
        Event.SUPREME_COURT_UPHOLDS_CASACION,
        Actor.COURT,
        State.TRIBUNAL_ON_FAVOURABLE,
        "Ley 20.600 art. 26",
        (),
        True,
        (),
        (),
    ),
    Transition(
        State.RCA_UNFAVOURABLE,
        Event.FILE_RECLAMACION,
        Actor.TITULAR,
        State.RECLAMACION_ON_UNFAVOURABLE,
        "Ley 19.300 arts. 20, 29, 30 bis (Ley 21.850)",
        ("within_reclamacion_period",),
        False,
        (),
        (),
    ),
    Transition(
        State.RCA_UNFAVOURABLE,
        Event.FILE_RECLAMACION,
        Actor.CITIZEN,
        State.RECLAMACION_ON_UNFAVOURABLE,
        "Ley 19.300 arts. 20, 29, 30 bis (Ley 21.850)",
        ("within_reclamacion_period", "actor_has_standing"),
        False,
        (),
        (),
    ),
    Transition(
        State.RECLAMACION_ON_UNFAVOURABLE,
        Event.FILE_RECLAMACION,
        Actor.TITULAR,
        State.RECLAMACION_ON_UNFAVOURABLE,
        "Ley 19.300 art. 20 d (Ley 21.850)",
        ("within_reclamacion_period",),
        False,
        (),
        (),
    ),
    Transition(
        State.RECLAMACION_ON_UNFAVOURABLE,
        Event.FILE_RECLAMACION,
        Actor.CITIZEN,
        State.RECLAMACION_ON_UNFAVOURABLE,
        "Ley 19.300 art. 20 d (Ley 21.850)",
        ("within_reclamacion_period", "actor_has_standing"),
        False,
        (),
        (),
    ),
    Transition(
        State.RCA_UNFAVOURABLE,
        Event.BECOMES_FIRM,
        Actor.CLOCK,
        State.RCA_FIRM_UNFAVOURABLE,
        "Ley 19.300 arts. 20, 25",
        ("reclamacion_period_lapsed",),
        False,
        (),
        (),
    ),
    Transition(
        State.RECLAMACION_ON_UNFAVOURABLE,
        Event.REJECT_RECLAMACION,
        Actor.SEA,
        State.DECIDED_ON_UNFAVOURABLE,
        "Ley 19.300 art. 20 (Ley 21.850)",
        ("is_dia",),
        False,
        (),
        (),
    ),
    Transition(
        State.RECLAMACION_ON_UNFAVOURABLE,
        Event.REJECT_RECLAMACION,
        Actor.MINISTERS,
        State.DECIDED_ON_UNFAVOURABLE,
        "Ley 19.300 art. 20 (Ley 21.850)",
        ("is_eia",),
        False,
        (),
        (),
    ),
    Transition(
        State.RECLAMACION_ON_UNFAVOURABLE,
        Event.UPHOLD_RECLAMACION_MODIFYING,
        Actor.SEA,
        State.DECIDED_ON_UNFAVOURABLE,
        "Ley 19.300 art. 20 (Ley 21.850)",
        ("is_dia",),
        False,
        (),
        (),
    ),
    Transition(
        State.RECLAMACION_ON_UNFAVOURABLE,
        Event.UPHOLD_RECLAMACION_MODIFYING,
        Actor.MINISTERS,
        State.DECIDED_ON_UNFAVOURABLE,
        "Ley 19.300 art. 20 (Ley 21.850)",
        ("is_eia",),
        False,
        (),
        (),
    ),
    Transition(
        State.RECLAMACION_ON_UNFAVOURABLE,
        Event.UPHOLD_RECLAMACION_REVERSING,
        Actor.SEA,
        State.REVERSED_TO_FAVOURABLE,
        "Ley 19.300 art. 20 (Ley 21.850)",
        ("is_dia",),
        False,
        (),
        (),
    ),
    Transition(
        State.RECLAMACION_ON_UNFAVOURABLE,
        Event.UPHOLD_RECLAMACION_REVERSING,
        Actor.MINISTERS,
        State.REVERSED_TO_FAVOURABLE,
        "Ley 19.300 art. 20 (Ley 21.850)",
        ("is_eia",),
        False,
        (),
        (),
    ),
    Transition(
        State.RECLAMACION_ON_UNFAVOURABLE,
        Event.DEEMED_REJECTION,
        Actor.CLOCK,
        State.DECIDED_ON_UNFAVOURABLE,
        "Ley 19.300 art. 20 g (Ley 21.850)",
        ("decision_period_lapsed", "decision_requested"),
        False,
        (),
        (),
    ),
    Transition(
        State.DECIDED_ON_UNFAVOURABLE,
        Event.SUE_IN_TRIBUNAL,
        Actor.TITULAR,
        State.TRIBUNAL_ON_UNFAVOURABLE,
        "Ley 19.300 art. 20 e; Ley 20.600 arts. 17 N° 5, 6, 18 N° 5",
        ("actor_filed_reclamacion", "within_court_period"),
        False,
        (),
        (),
    ),
    Transition(
        State.DECIDED_ON_UNFAVOURABLE,
        Event.SUE_IN_TRIBUNAL,
        Actor.CITIZEN,
        State.TRIBUNAL_ON_UNFAVOURABLE,
        "Ley 19.300 art. 20 e; Ley 20.600 arts. 17 N° 5, 6, 18 N° 5",
        ("actor_filed_reclamacion", "within_court_period", "actor_has_standing"),
        False,
        (),
        (),
    ),
    Transition(
        State.DECIDED_ON_UNFAVOURABLE,
        Event.BECOMES_FIRM,
        Actor.CLOCK,
        State.RCA_FIRM_UNFAVOURABLE,
        "Ley 19.300 art. 20 e",
        ("court_period_lapsed",),
        False,
        (),
        (),
    ),
    Transition(
        State.REVERSED_TO_UNFAVOURABLE,
        Event.SUE_IN_TRIBUNAL,
        Actor.TITULAR,
        State.TRIBUNAL_ON_UNFAVOURABLE,
        "Ley 19.300 art. 20 e; Ley 20.600 arts. 17 N° 5, 6, 18 N° 5",
        ("actor_filed_reclamacion", "within_court_period"),
        False,
        (),
        (),
    ),
    Transition(
        State.REVERSED_TO_UNFAVOURABLE,
        Event.SUE_IN_TRIBUNAL,
        Actor.CITIZEN,
        State.TRIBUNAL_ON_UNFAVOURABLE,
        "Ley 19.300 art. 20 e; Ley 20.600 arts. 17 N° 5, 6, 18 N° 5",
        ("actor_filed_reclamacion", "within_court_period", "actor_has_standing"),
        False,
        (),
        (),
    ),
    Transition(
        State.REVERSED_TO_UNFAVOURABLE,
        Event.BECOMES_FIRM,
        Actor.CLOCK,
        State.RCA_FIRM_UNFAVOURABLE,
        "Ley 19.300 art. 20 e",
        ("court_period_lapsed",),
        False,
        (),
        (),
    ),
    Transition(
        State.TRIBUNAL_ON_UNFAVOURABLE,
        Event.TRIBUNAL_CONFIRMS,
        Actor.COURT,
        State.SENTENCED_ON_UNFAVOURABLE,
        "Ley 20.600 arts. 17 N° 5, 30",
        (),
        False,
        (),
        (),
    ),
    Transition(
        State.TRIBUNAL_ON_UNFAVOURABLE,
        Event.TRIBUNAL_ANNULS,
        Actor.COURT,
        State.ANNULLED_ON_UNFAVOURABLE,
        "Ley 20.600 art. 30",
        (),
        False,
        (),
        (),
    ),
    Transition(
        State.TRIBUNAL_ON_UNFAVOURABLE,
        Event.GRANT_INJUNCTION,
        Actor.COURT,
        State.TRIBUNAL_ON_UNFAVOURABLE,
        "Ley 20.600 art. 24 (Ley 21.850)",
        ("injunction_within_6_months",),
        False,
        (),
        (),
    ),
    Transition(
        State.TRIBUNAL_ON_UNFAVOURABLE,
        Event.APPEAL_INTERLOCUTORY,
        Actor.TITULAR,
        State.TRIBUNAL_ON_UNFAVOURABLE,
        "Ley 20.600 art. 26",
        ("within_interlocutory_period",),
        False,
        (),
        (),
    ),
    Transition(
        State.TRIBUNAL_ON_UNFAVOURABLE,
        Event.APPEAL_INTERLOCUTORY,
        Actor.CITIZEN,
        State.TRIBUNAL_ON_UNFAVOURABLE,
        "Ley 20.600 art. 26",
        ("within_interlocutory_period", "actor_has_standing"),
        False,
        (),
        (),
    ),
    Transition(
        State.TRIBUNAL_ON_UNFAVOURABLE,
        Event.COURT_OF_APPEALS_RULES,
        Actor.COURT,
        State.TRIBUNAL_ON_UNFAVOURABLE,
        "Ley 20.600 art. 26",
        (),
        False,
        (),
        (),
    ),
    Transition(
        State.SENTENCED_ON_UNFAVOURABLE,
        Event.FILE_CASACION,
        Actor.TITULAR,
        State.CASSATION_ON_UNFAVOURABLE,
        "Ley 20.600 art. 26",
        ("within_casacion_period",),
        False,
        (),
        (),
    ),
    Transition(
        State.SENTENCED_ON_UNFAVOURABLE,
        Event.FILE_CASACION,
        Actor.CITIZEN,
        State.CASSATION_ON_UNFAVOURABLE,
        "Ley 20.600 art. 26",
        ("within_casacion_period", "actor_has_standing"),
        False,
        (),
        (),
    ),
    Transition(
        State.ANNULLED_ON_UNFAVOURABLE,
        Event.FILE_CASACION,
        Actor.TITULAR,
        State.CASSATION_ON_ANNULMENT_UNFAVOURABLE,
        "Ley 20.600 art. 26",
        ("within_casacion_period",),
        False,
        (),
        (),
    ),
    Transition(
        State.ANNULLED_ON_UNFAVOURABLE,
        Event.FILE_CASACION,
        Actor.CITIZEN,
        State.CASSATION_ON_ANNULMENT_UNFAVOURABLE,
        "Ley 20.600 art. 26",
        ("within_casacion_period", "actor_has_standing"),
        False,
        (),
        (),
    ),
    Transition(
        State.SENTENCED_ON_UNFAVOURABLE,
        Event.BECOMES_FIRM,
        Actor.CLOCK,
        State.RCA_FIRM_UNFAVOURABLE,
        "Ley 20.600 art. 26",
        ("casacion_period_lapsed",),
        True,
        (),
        (),
    ),
    Transition(
        State.CASSATION_ON_UNFAVOURABLE,
        Event.SUPREME_COURT_REJECTS_CASACION,
        Actor.COURT,
        State.RCA_FIRM_UNFAVOURABLE,
        "Ley 20.600 art. 26",
        (),
        True,
        (),
        (),
    ),
    Transition(
        State.ANNULLED_ON_UNFAVOURABLE,
        Event.REOPEN_AFTER_ANNULMENT,
        Actor.SEA,
        State.RECLAMACION_ON_UNFAVOURABLE,
        "Ley 20.600 arts. 17 N° 5, 30",
        ("casacion_period_lapsed",),
        True,
        (),
        (),
    ),
    Transition(
        State.CASSATION_ON_ANNULMENT_UNFAVOURABLE,
        Event.SUPREME_COURT_REJECTS_CASACION,
        Actor.COURT,
        State.RECLAMACION_ON_UNFAVOURABLE,
        "Ley 20.600 arts. 26, 30",
        (),
        True,
        (),
        (),
    ),
    Transition(
        State.CASSATION_ON_UNFAVOURABLE,
        Event.SUPREME_COURT_UPHOLDS_CASACION,
        Actor.COURT,
        State.TRIBUNAL_ON_UNFAVOURABLE,
        "Ley 20.600 art. 26",
        (),
        True,
        (),
        (),
    ),
    Transition(
        State.CASSATION_ON_ANNULMENT_UNFAVOURABLE,
        Event.SUPREME_COURT_UPHOLDS_CASACION,
        Actor.COURT,
        State.TRIBUNAL_ON_UNFAVOURABLE,
        "Ley 20.600 art. 26",
        (),
        True,
        (),
        (),
    ),
    Transition(
        State.RCA_FIRM_UNFAVOURABLE,
        Event.FILE_ANEW,
        Actor.TITULAR,
        State.TO_BE_FILED,
        "Ley 19.300 art. 21",
        (),
        False,
        (),
        (),
    ),
    Transition(
        State.RCA_FIRM_FAVOURABLE,
        Event.REPORT_EXECUTION_START,
        Actor.TITULAR,
        State.EXECUTING,
        "Ley 19.300 art. 25 ter; RSEIA art. 73",
        ("within_5_anos_of_notification",),
        False,
        (),
        (),
    ),
    Transition(
        State.RCA_FIRM_FAVOURABLE,
        Event.REQUIRE_LAPSE_DECLARATION,
        Actor.SMA,
        State.LAPSE_VERIFIED,
        "Ley 19.300 art. 25 ter; RSEIA art. 73; LOSMA art. 3 l",
        ("five_anos_without_execution",),
        False,
        (),
        (),
    ),
    Transition(
        State.DEEMED_APPROVED,
        Event.REPORT_EXECUTION_START,
        Actor.TITULAR,
        State.EXECUTING,
        "Ley 19.300 art. 25 ter; RSEIA art. 73",
        ("within_5_anos_of_notification",),
        False,
        (),
        (),
    ),
    Transition(
        State.DEEMED_APPROVED,
        Event.REQUIRE_LAPSE_DECLARATION,
        Actor.SMA,
        State.LAPSE_VERIFIED,
        "Ley 19.300 art. 25 ter; RSEIA art. 73; LOSMA art. 3 l",
        ("five_anos_without_execution",),
        False,
        (),
        (),
    ),
    Transition(
        State.EXECUTING,
        Event.REQUIRE_LAPSE_DECLARATION,
        Actor.SMA,
        State.LAPSE_VERIFIED,
        "LOSMA art. 3 l",
        ("grave_repeated_infringements",),
        False,
        (),
        (),
    ),
    Transition(
        State.LAPSE_VERIFIED,
        Event.DECLARE_LAPSE,
        Actor.SEA,
        State.RCA_LAPSED,
        "Ley 19.300 art. 25 ter; RSEIA art. 73; LOSMA art. 3 l",
        (),
        False,
        (),
        (),
    ),
    Transition(
        State.EXECUTING,
        Event.REQUEST_REVISION,
        Actor.SEA,
        State.REVISION_UNDERWAY,
        "Ley 19.300 art. 25 quinquies; RSEIA art. 74",
        ("revision_grounds",),
        False,
        (),
        (),
    ),
    Transition(
        State.EXECUTING,
        Event.REQUEST_REVISION,
        Actor.TITULAR,
        State.REVISION_UNDERWAY,
        "Ley 19.300 art. 25 quinquies; RSEIA art. 74",
        ("revision_grounds",),
        False,
        (),
        (),
    ),
    Transition(
        State.EXECUTING,
        Event.REQUEST_REVISION,
        Actor.SMA,
        State.REVISION_UNDERWAY,
        "Ley 19.300 art. 25 quinquies; RSEIA art. 74",
        ("revision_grounds",),
        False,
        (),
        (),
    ),
    Transition(
        State.EXECUTING,
        Event.REQUEST_REVISION,
        Actor.CITIZEN,
        State.REVISION_UNDERWAY,
        "Ley 19.300 art. 25 quinquies; RSEIA art. 74",
        ("revision_grounds", "actor_directly_affected"),
        False,
        (),
        (),
    ),
    Transition(
        State.REVISION_UNDERWAY,
        Event.DECIDE_REVISION,
        Actor.SEA,
        State.EXECUTING,
        "Ley 19.300 art. 25 quinquies; RSEIA art. 74",
        ("revision_hearing_held",),
        False,
        (),
        (),
    ),
    Transition(State.EXECUTING, Event.INSPECT, Actor.SMA, State.EXECUTING, "LOSMA arts. 24-26", (), False, (), ()),
    Transition(
        State.EXECUTING,
        Event.ORDER_PROVISIONAL_SUSPENSION,
        Actor.SMA,
        State.PROVISIONALLY_SUSPENDED,
        "Ley 20.600 art. 17 N° 4",
        ("tribunal_authorised",),
        True,
        (),
        (),
    ),
    Transition(
        State.PROVISIONALLY_SUSPENDED,
        Event.LIFT_PROVISIONAL_SUSPENSION,
        Actor.SMA,
        State.EXECUTING,
        "Ley 20.600 art. 17 N° 4",
        (),
        True,
        (),
        (),
    ),
    Transition(
        State.EXECUTING,
        Event.FORMULATE_CHARGES,
        Actor.SMA,
        State.SANCTION_PROCEDURE,
        "LOSMA arts. 36, 37",
        ("infringement_found", "within_3_anos_of_offence"),
        False,
        (),
        (),
    ),
    Transition(
        State.SANCTION_PROCEDURE,
        Event.FILE_COMPLIANCE_PROGRAMME,
        Actor.TITULAR,
        State.PROGRAMME_FILED,
        "LOSMA art. 42",
        ("within_10_dias_of_charges", "programme_not_barred"),
        False,
        (),
        (),
    ),
    Transition(
        State.PROGRAMME_FILED,
        Event.APPROVE_COMPLIANCE_PROGRAMME,
        Actor.SMA,
        State.PROGRAMME_RUNNING,
        "LOSMA art. 42",
        (),
        False,
        (),
        (),
    ),
    Transition(
        State.PROGRAMME_FILED,
        Event.REJECT_COMPLIANCE_PROGRAMME,
        Actor.SMA,
        State.SANCTION_PROCEDURE,
        "LOSMA art. 42",
        (),
        True,
        (),
        (),
    ),
    Transition(
        State.PROGRAMME_RUNNING,
        Event.DECLARE_PROGRAMME_MET,
        Actor.SMA,
        State.EXECUTING,
        "LOSMA art. 42",
        (),
        False,
        (),
        (),
    ),
    Transition(
        State.PROGRAMME_RUNNING,
        Event.DECLARE_PROGRAMME_BREACHED,
        Actor.SMA,
        State.SANCTION_PROCEDURE,
        "LOSMA art. 42",
        (),
        False,
        (),
        (),
    ),
    Transition(
        State.SANCTION_PROCEDURE,
        Event.IMPOSE_WARNING_OR_FINE,
        Actor.SMA,
        State.SANCTION_IMPOSED,
        "LOSMA arts. 38, 39",
        (),
        False,
        (),
        (),
    ),
    Transition(
        State.SANCTION_PROCEDURE,
        Event.ORDER_CLOSURE,
        Actor.SMA,
        State.CLOSURE_IN_CONSULTA,
        "LOSMA arts. 38, 39; Ley 20.600 art. 17 N° 4",
        ("class_grave_or_gravisima",),
        False,
        (),
        (),
    ),
    Transition(
        State.SANCTION_PROCEDURE,
        Event.REVOKE_RCA,
        Actor.SMA,
        State.REVOCATION_IN_CONSULTA,
        "LOSMA arts. 38, 39; Ley 20.600 art. 17 N° 4",
        ("class_grave_or_gravisima",),
        False,
        (),
        (),
    ),
    Transition(
        State.CLOSURE_IN_CONSULTA,
        Event.CONSULTA_APPROVES,
        Actor.COURT,
        State.SANCTION_IMPOSED,
        "Ley 20.600 art. 17 N° 4",
        (),
        False,
        (),
        (),
    ),
    Transition(
        State.REVOCATION_IN_CONSULTA,
        Event.CONSULTA_APPROVES,
        Actor.COURT,
        State.RCA_REVOKED,
        "Ley 20.600 art. 17 N° 4",
        (),
        False,
        (),
        (),
    ),
    Transition(
        State.CLOSURE_IN_CONSULTA,
        Event.CONSULTA_REJECTS,
        Actor.COURT,
        State.SANCTION_PROCEDURE,
        "Ley 20.600 art. 17 N° 4",
        (),
        True,
        (),
        (),
    ),
    Transition(
        State.REVOCATION_IN_CONSULTA,
        Event.CONSULTA_REJECTS,
        Actor.COURT,
        State.SANCTION_PROCEDURE,
        "Ley 20.600 art. 17 N° 4",
        (),
        True,
        (),
        (),
    ),
    Transition(
        State.SANCTION_IMPOSED,
        Event.CLAIM_AGAINST_SMA,
        Actor.TITULAR,
        State.SANCTION_CHALLENGED,
        "LOSMA art. 56",
        ("within_15_dias_habiles_of_sanction",),
        False,
        (),
        (),
    ),
    Transition(
        State.SANCTION_IMPOSED,
        Event.PAY_FINE_WITH_DISCOUNT,
        Actor.TITULAR,
        State.EXECUTING,
        "LOSMA art. 56",
        ("within_5_dias_habiles_of_sanction", "sanction_is_fine"),
        True,
        (),
        (),
    ),
    Transition(
        State.SANCTION_IMPOSED,
        Event.BECOMES_FIRM,
        Actor.CLOCK,
        State.EXECUTING,
        "LOSMA art. 56",
        ("court_period_lapsed",),
        True,
        (),
        (),
    ),
    Transition(
        State.SANCTION_CHALLENGED,
        Event.TRIBUNAL_UPHOLDS_SANCTION,
        Actor.COURT,
        State.EXECUTING,
        "LOSMA art. 56",
        (),
        True,
        (),
        (),
    ),
    Transition(
        State.SANCTION_CHALLENGED,
        Event.TRIBUNAL_ANNULS_SANCTION,
        Actor.COURT,
        State.EXECUTING,
        "LOSMA art. 56",
        (),
        True,
        (),
        (),
    ),
)


def step(state: State, event: Event, actor: Actor, facts: frozenset[str] = frozenset()) -> Transition | Rejection:
    """One step, as `Seia.step` in Lean: the row matching state, event and actor whose guards all hold.

    `facts` are the case facts the guards name; the caller computes them from the case. The row
    is what a case history records, with `KERNEL_SHA256`.
    """
    rows = [t for t in TABLE if t.source is state and t.event is event]
    mine = [t for t in rows if t.actor is actor]
    for t in mine:
        if all(g in facts for g in t.guards):
            return t
    if mine:
        missing = ", ".join(sorted(set(mine[0].guards) - facts))
        return Rejection(f"{event.value} in state {state.value} requires: {missing}", mine[0].legal_source)
    if rows:
        allowed = ", ".join(sorted({t.actor.value for t in rows}))
        return Rejection(
            f"{actor.value} may not {event.value} a case in state {state.value}; only {allowed}", rows[0].legal_source
        )
    return Rejection(f"{event.value} is not allowed in state {state.value}", None)


def facts_after(row: Transition, facts: frozenset[str]) -> frozenset[str]:
    """The case's facts after `row`'s step, as `Seia.Transition.factsAfter`: its clears removed, its sets added."""
    return (facts - frozenset(row.clears)) | frozenset(row.sets)


def transition(state: State, event: Event, actor: Actor, facts: frozenset[str] = frozenset()) -> State | Rejection:
    """The state `step` leads to, or its rejection."""
    result = step(state, event, actor, facts)
    return result if isinstance(result, Rejection) else result.target


CALENDAR_START: date = date(2021, 1, 1)
"""The first day the holiday calendar covers (`Seia.calendarStart`)."""

CALENDAR_END: date = date(2027, 12, 31)
"""The last day the holiday calendar covers; días hábiles after it are not known."""

HABIL_SEARCH: int = 14
"""How many days `next_dia_habil` looks ahead (`Seia.habilSearch`)."""


@dataclass(frozen=True)
class Holiday:
    """A national holiday, the law that makes it one, and why it is not verified ("" if it is)."""

    day: date
    name: str
    legal_source: str
    unverified: str


HOLIDAYS: tuple[Holiday, ...] = (
    Holiday(date(2021, 1, 1), "Año Nuevo", "Ley 2.977 art. 1 N° 2", ""),
    Holiday(date(2021, 4, 2), "Viernes Santo", "Ley 2.977 art. 1 N° 3", ""),
    Holiday(date(2021, 4, 3), "Sábado Santo", "Ley 2.977 art. 1 N° 3", ""),
    Holiday(
        date(2021, 5, 1),
        "Día Nacional del Trabajo",
        "Ley 19.973 art. 2",
        "Ley 19.973 art. 2 presupposes the holiday; the norm that declared it was not located",
    ),
    Holiday(date(2021, 5, 21), "Día de las Glorias Navales", "Ley 2.977 art. 1 N° 5", ""),
    Holiday(date(2021, 6, 21), "Día Nacional de los Pueblos Indígenas", "Ley 21.357 art. transitorio", ""),
    Holiday(date(2021, 6, 28), "San Pedro y San Pablo", "Ley 2.977 art. 1 N° 2; Ley 19.668", ""),
    Holiday(date(2021, 7, 16), "Virgen del Carmen", "Ley 20.148 art. 1", ""),
    Holiday(date(2021, 8, 15), "Asunción de la Virgen", "Ley 2.977 art. 1 N° 2", ""),
    Holiday(date(2021, 9, 17), "Feriado adicional de Fiestas Patrias", "Ley 20.983", ""),
    Holiday(date(2021, 9, 18), "Independencia Nacional", "Ley 2.977 art. 1 N° 4", ""),
    Holiday(date(2021, 9, 19), "Día de las Glorias del Ejército", "Ley 2.977 art. 1 N° 5", ""),
    Holiday(date(2021, 10, 11), "Encuentro de Dos Mundos", "Ley 19.668", ""),
    Holiday(date(2021, 10, 31), "Día de las Iglesias Evangélicas y Protestantes", "Ley 20.299 arts. 1-2", ""),
    Holiday(date(2021, 11, 1), "Día de Todos los Santos", "Ley 2.977 art. 1 N° 2", ""),
    Holiday(date(2021, 12, 8), "Inmaculada Concepción", "Ley 2.977 art. 1 N° 2", ""),
    Holiday(date(2021, 12, 25), "Navidad", "Ley 2.977 art. 1 N° 2", ""),
    Holiday(date(2022, 1, 1), "Año Nuevo", "Ley 2.977 art. 1 N° 2", ""),
    Holiday(date(2022, 4, 15), "Viernes Santo", "Ley 2.977 art. 1 N° 3", ""),
    Holiday(date(2022, 4, 16), "Sábado Santo", "Ley 2.977 art. 1 N° 3", ""),
    Holiday(
        date(2022, 5, 1),
        "Día Nacional del Trabajo",
        "Ley 19.973 art. 2",
        "Ley 19.973 art. 2 presupposes the holiday; the norm that declared it was not located",
    ),
    Holiday(date(2022, 5, 21), "Día de las Glorias Navales", "Ley 2.977 art. 1 N° 5", ""),
    Holiday(
        date(2022, 6, 21),
        "Día Nacional de los Pueblos Indígenas",
        "Ley 21.357",
        "solstice date from the press calendars, not checked against SHOA",
    ),
    Holiday(date(2022, 6, 27), "San Pedro y San Pablo", "Ley 2.977 art. 1 N° 2; Ley 19.668", ""),
    Holiday(date(2022, 7, 16), "Virgen del Carmen", "Ley 20.148 art. 1", ""),
    Holiday(date(2022, 8, 15), "Asunción de la Virgen", "Ley 2.977 art. 1 N° 2", ""),
    Holiday(date(2022, 9, 16), "Feriado nacional 16 de septiembre de 2022", "Ley 21.482", ""),
    Holiday(date(2022, 9, 18), "Independencia Nacional", "Ley 2.977 art. 1 N° 4", ""),
    Holiday(date(2022, 9, 19), "Día de las Glorias del Ejército", "Ley 2.977 art. 1 N° 5", ""),
    Holiday(date(2022, 10, 10), "Encuentro de Dos Mundos", "Ley 19.668", ""),
    Holiday(date(2022, 10, 31), "Día de las Iglesias Evangélicas y Protestantes", "Ley 20.299 arts. 1-2", ""),
    Holiday(date(2022, 11, 1), "Día de Todos los Santos", "Ley 2.977 art. 1 N° 2", ""),
    Holiday(date(2022, 12, 8), "Inmaculada Concepción", "Ley 2.977 art. 1 N° 2", ""),
    Holiday(date(2022, 12, 25), "Navidad", "Ley 2.977 art. 1 N° 2", ""),
    Holiday(date(2023, 1, 1), "Año Nuevo", "Ley 2.977 art. 1 N° 2", ""),
    Holiday(date(2023, 1, 2), "Feriado adicional de Año Nuevo", "Ley 20.983", ""),
    Holiday(date(2023, 4, 7), "Viernes Santo", "Ley 2.977 art. 1 N° 3", ""),
    Holiday(date(2023, 4, 8), "Sábado Santo", "Ley 2.977 art. 1 N° 3", ""),
    Holiday(
        date(2023, 5, 1),
        "Día Nacional del Trabajo",
        "Ley 19.973 art. 2",
        "Ley 19.973 art. 2 presupposes the holiday; the norm that declared it was not located",
    ),
    Holiday(date(2023, 5, 21), "Día de las Glorias Navales", "Ley 2.977 art. 1 N° 5", ""),
    Holiday(
        date(2023, 6, 21),
        "Día Nacional de los Pueblos Indígenas",
        "Ley 21.357",
        "solstice date from the press calendars, not checked against SHOA",
    ),
    Holiday(date(2023, 6, 26), "San Pedro y San Pablo", "Ley 2.977 art. 1 N° 2; Ley 19.668", ""),
    Holiday(date(2023, 7, 16), "Virgen del Carmen", "Ley 20.148 art. 1", ""),
    Holiday(date(2023, 8, 15), "Asunción de la Virgen", "Ley 2.977 art. 1 N° 2", ""),
    Holiday(date(2023, 9, 18), "Independencia Nacional", "Ley 2.977 art. 1 N° 4", ""),
    Holiday(date(2023, 9, 19), "Día de las Glorias del Ejército", "Ley 2.977 art. 1 N° 5", ""),
    Holiday(date(2023, 10, 9), "Encuentro de Dos Mundos", "Ley 19.668", ""),
    Holiday(date(2023, 10, 27), "Día de las Iglesias Evangélicas y Protestantes", "Ley 20.299 arts. 1-2", ""),
    Holiday(date(2023, 11, 1), "Día de Todos los Santos", "Ley 2.977 art. 1 N° 2", ""),
    Holiday(date(2023, 12, 8), "Inmaculada Concepción", "Ley 2.977 art. 1 N° 2", ""),
    Holiday(date(2023, 12, 25), "Navidad", "Ley 2.977 art. 1 N° 2", ""),
    Holiday(date(2024, 1, 1), "Año Nuevo", "Ley 2.977 art. 1 N° 2", ""),
    Holiday(date(2024, 3, 29), "Viernes Santo", "Ley 2.977 art. 1 N° 3", ""),
    Holiday(date(2024, 3, 30), "Sábado Santo", "Ley 2.977 art. 1 N° 3", ""),
    Holiday(
        date(2024, 5, 1),
        "Día Nacional del Trabajo",
        "Ley 19.973 art. 2",
        "Ley 19.973 art. 2 presupposes the holiday; the norm that declared it was not located",
    ),
    Holiday(date(2024, 5, 21), "Día de las Glorias Navales", "Ley 2.977 art. 1 N° 5", ""),
    Holiday(
        date(2024, 6, 20),
        "Día Nacional de los Pueblos Indígenas",
        "Ley 21.357",
        "solstice date from the press calendars, not checked against SHOA",
    ),
    Holiday(date(2024, 6, 29), "San Pedro y San Pablo", "Ley 2.977 art. 1 N° 2; Ley 19.668", ""),
    Holiday(date(2024, 7, 16), "Virgen del Carmen", "Ley 20.148 art. 1", ""),
    Holiday(date(2024, 8, 15), "Asunción de la Virgen", "Ley 2.977 art. 1 N° 2", ""),
    Holiday(date(2024, 9, 18), "Independencia Nacional", "Ley 2.977 art. 1 N° 4", ""),
    Holiday(date(2024, 9, 19), "Día de las Glorias del Ejército", "Ley 2.977 art. 1 N° 5", ""),
    Holiday(
        date(2024, 9, 20), "Feriado adicional de Fiestas Patrias", "Código del Trabajo art. 35 ter (Ley 20.215)", ""
    ),
    Holiday(date(2024, 10, 12), "Encuentro de Dos Mundos", "Ley 19.668", ""),
    Holiday(date(2024, 10, 31), "Día de las Iglesias Evangélicas y Protestantes", "Ley 20.299 arts. 1-2", ""),
    Holiday(date(2024, 11, 1), "Día de Todos los Santos", "Ley 2.977 art. 1 N° 2", ""),
    Holiday(date(2024, 12, 8), "Inmaculada Concepción", "Ley 2.977 art. 1 N° 2", ""),
    Holiday(date(2024, 12, 25), "Navidad", "Ley 2.977 art. 1 N° 2", ""),
    Holiday(date(2025, 1, 1), "Año Nuevo", "Ley 2.977 art. 1 N° 2", ""),
    Holiday(date(2025, 4, 18), "Viernes Santo", "Ley 2.977 art. 1 N° 3", ""),
    Holiday(date(2025, 4, 19), "Sábado Santo", "Ley 2.977 art. 1 N° 3", ""),
    Holiday(
        date(2025, 5, 1),
        "Día Nacional del Trabajo",
        "Ley 19.973 art. 2",
        "Ley 19.973 art. 2 presupposes the holiday; the norm that declared it was not located",
    ),
    Holiday(date(2025, 5, 21), "Día de las Glorias Navales", "Ley 2.977 art. 1 N° 5", ""),
    Holiday(
        date(2025, 6, 20),
        "Día Nacional de los Pueblos Indígenas",
        "Ley 21.357",
        "solstice date from the press calendars, not checked against SHOA",
    ),
    Holiday(date(2025, 6, 29), "San Pedro y San Pablo", "Ley 2.977 art. 1 N° 2; Ley 19.668", ""),
    Holiday(date(2025, 7, 16), "Virgen del Carmen", "Ley 20.148 art. 1", ""),
    Holiday(date(2025, 8, 15), "Asunción de la Virgen", "Ley 2.977 art. 1 N° 2", ""),
    Holiday(date(2025, 9, 18), "Independencia Nacional", "Ley 2.977 art. 1 N° 4", ""),
    Holiday(date(2025, 9, 19), "Día de las Glorias del Ejército", "Ley 2.977 art. 1 N° 5", ""),
    Holiday(date(2025, 10, 12), "Encuentro de Dos Mundos", "Ley 19.668", ""),
    Holiday(date(2025, 10, 31), "Día de las Iglesias Evangélicas y Protestantes", "Ley 20.299 arts. 1-2", ""),
    Holiday(date(2025, 11, 1), "Día de Todos los Santos", "Ley 2.977 art. 1 N° 2", ""),
    Holiday(date(2025, 12, 8), "Inmaculada Concepción", "Ley 2.977 art. 1 N° 2", ""),
    Holiday(date(2025, 12, 25), "Navidad", "Ley 2.977 art. 1 N° 2", ""),
    Holiday(date(2026, 1, 1), "Año Nuevo", "Ley 2.977 art. 1 N° 2", ""),
    Holiday(date(2026, 4, 3), "Viernes Santo", "Ley 2.977 art. 1 N° 3", ""),
    Holiday(date(2026, 4, 4), "Sábado Santo", "Ley 2.977 art. 1 N° 3", ""),
    Holiday(
        date(2026, 5, 1),
        "Día Nacional del Trabajo",
        "Ley 19.973 art. 2",
        "Ley 19.973 art. 2 presupposes the holiday; the norm that declared it was not located",
    ),
    Holiday(date(2026, 5, 21), "Día de las Glorias Navales", "Ley 2.977 art. 1 N° 5", ""),
    Holiday(
        date(2026, 6, 21),
        "Día Nacional de los Pueblos Indígenas",
        "Ley 21.357",
        "solstice date from the press calendars, not checked against SHOA",
    ),
    Holiday(date(2026, 6, 29), "San Pedro y San Pablo", "Ley 2.977 art. 1 N° 2; Ley 19.668", ""),
    Holiday(date(2026, 7, 16), "Virgen del Carmen", "Ley 20.148 art. 1", ""),
    Holiday(date(2026, 8, 15), "Asunción de la Virgen", "Ley 2.977 art. 1 N° 2", ""),
    Holiday(date(2026, 9, 18), "Independencia Nacional", "Ley 2.977 art. 1 N° 4", ""),
    Holiday(date(2026, 9, 19), "Día de las Glorias del Ejército", "Ley 2.977 art. 1 N° 5", ""),
    Holiday(date(2026, 10, 12), "Encuentro de Dos Mundos", "Ley 19.668", ""),
    Holiday(date(2026, 10, 31), "Día de las Iglesias Evangélicas y Protestantes", "Ley 20.299 arts. 1-2", ""),
    Holiday(date(2026, 11, 1), "Día de Todos los Santos", "Ley 2.977 art. 1 N° 2", ""),
    Holiday(date(2026, 12, 8), "Inmaculada Concepción", "Ley 2.977 art. 1 N° 2", ""),
    Holiday(date(2026, 12, 25), "Navidad", "Ley 2.977 art. 1 N° 2", ""),
    Holiday(
        date(2027, 1, 1),
        "Año Nuevo",
        "Ley 2.977 art. 1 N° 2",
        "future year: a one-off law or a weekday election may still add a holiday",
    ),
    Holiday(
        date(2027, 3, 26),
        "Viernes Santo",
        "Ley 2.977 art. 1 N° 3",
        "future year: a one-off law or a weekday election may still add a holiday",
    ),
    Holiday(
        date(2027, 3, 27),
        "Sábado Santo",
        "Ley 2.977 art. 1 N° 3",
        "future year: a one-off law or a weekday election may still add a holiday",
    ),
    Holiday(
        date(2027, 5, 1),
        "Día Nacional del Trabajo",
        "Ley 19.973 art. 2",
        "future year: a one-off law or a weekday election may still add a holiday; Ley 19.973 art. 2 presupposes the holiday; the norm that declared it was not located",
    ),
    Holiday(
        date(2027, 5, 21),
        "Día de las Glorias Navales",
        "Ley 2.977 art. 1 N° 5",
        "future year: a one-off law or a weekday election may still add a holiday",
    ),
    Holiday(
        date(2027, 6, 21),
        "Día Nacional de los Pueblos Indígenas",
        "Ley 21.357",
        "future year: a one-off law or a weekday election may still add a holiday; solstice date from the press calendars, not checked against SHOA",
    ),
    Holiday(
        date(2027, 6, 28),
        "San Pedro y San Pablo",
        "Ley 2.977 art. 1 N° 2; Ley 19.668",
        "future year: a one-off law or a weekday election may still add a holiday",
    ),
    Holiday(
        date(2027, 7, 16),
        "Virgen del Carmen",
        "Ley 20.148 art. 1",
        "future year: a one-off law or a weekday election may still add a holiday",
    ),
    Holiday(
        date(2027, 8, 15),
        "Asunción de la Virgen",
        "Ley 2.977 art. 1 N° 2",
        "future year: a one-off law or a weekday election may still add a holiday",
    ),
    Holiday(
        date(2027, 9, 17),
        "Feriado adicional de Fiestas Patrias",
        "Ley 20.983",
        "future year: a one-off law or a weekday election may still add a holiday",
    ),
    Holiday(
        date(2027, 9, 18),
        "Independencia Nacional",
        "Ley 2.977 art. 1 N° 4",
        "future year: a one-off law or a weekday election may still add a holiday",
    ),
    Holiday(
        date(2027, 9, 19),
        "Día de las Glorias del Ejército",
        "Ley 2.977 art. 1 N° 5",
        "future year: a one-off law or a weekday election may still add a holiday",
    ),
    Holiday(
        date(2027, 10, 11),
        "Encuentro de Dos Mundos",
        "Ley 19.668",
        "future year: a one-off law or a weekday election may still add a holiday",
    ),
    Holiday(
        date(2027, 10, 31),
        "Día de las Iglesias Evangélicas y Protestantes",
        "Ley 20.299 arts. 1-2",
        "future year: a one-off law or a weekday election may still add a holiday",
    ),
    Holiday(
        date(2027, 11, 1),
        "Día de Todos los Santos",
        "Ley 2.977 art. 1 N° 2",
        "future year: a one-off law or a weekday election may still add a holiday",
    ),
    Holiday(
        date(2027, 12, 8),
        "Inmaculada Concepción",
        "Ley 2.977 art. 1 N° 2",
        "future year: a one-off law or a weekday election may still add a holiday",
    ),
    Holiday(
        date(2027, 12, 25),
        "Navidad",
        "Ley 2.977 art. 1 N° 2",
        "future year: a one-off law or a weekday election may still add a holiday",
    ),
)
"""The national holidays of 2021-2027, as `Seia.holidays` (sources: corpus `seia/holidays.md`)."""

_HOLIDAY_DAYS: frozenset[date] = frozenset(h.day for h in HOLIDAYS)


class CalendarRangeError(ValueError):
    """A date outside the holiday calendar, whose días hábiles are not known."""


def _check_in_calendar(day: date) -> None:
    if not CALENDAR_START <= day <= CALENDAR_END:
        raise CalendarRangeError(
            f"{day.isoformat()} is outside the holiday calendar "
            f"({CALENDAR_START.isoformat()} to {CALENDAR_END.isoformat()})"
        )


_SATURDAY: int = 5
"""`date.weekday()` of Saturday; Monday is 0, as `Seia.weekday`."""


def _is_habil(day: date) -> bool:
    return day.weekday() < _SATURDAY and day not in _HOLIDAY_DAYS


def is_dia_habil(day: date) -> bool:
    """Monday to Friday and not a holiday (RSEIA art. 23), as `Seia.isHabil`."""
    _check_in_calendar(day)
    return _is_habil(day)


def next_dia_habil(day: date) -> date:
    """The first día hábil after `day`, as `Seia.nextHabil`."""
    candidate = day + timedelta(days=1)
    for _ in range(HABIL_SEARCH):
        if _is_habil(candidate):
            break
        candidate += timedelta(days=1)
    _check_in_calendar(candidate)
    return candidate


def add_dias_habiles(start: date, n: int) -> date:
    """The last day of a plazo of `n` días hábiles notified on `start`, as `Seia.addDiasHabiles`.

    Counted from the day after notification (Ley 19.300 art. 88; RSEIA art. 23). Raises
    `CalendarRangeError` when `start` or the result is outside the calendar.
    """
    if n < 0:
        raise ValueError("a plazo cannot have a negative number of días")
    _check_in_calendar(start)
    day = start
    for _ in range(n):
        day = next_dia_habil(day)
    return day


def dias_habiles_between(start: date, end: date) -> int:
    """The días hábiles after `start` up to and including `end`, as `Seia.diasHabilesBetween`."""
    _check_in_calendar(start)
    _check_in_calendar(end)
    count = 0
    day = start + timedelta(days=1)
    while day <= end:
        count += _is_habil(day)
        day += timedelta(days=1)
    return count


@dataclass(frozen=True)
class ClockRunning:
    """The clock runs, counting días hábiles from the day after `since`."""

    since: date


@dataclass(frozen=True)
class ClockStopped:
    """The clock stopped on `since` because the case entered `reason` (one of `CLOCK_STOPPED`)."""

    since: date
    reason: State


@dataclass(frozen=True)
class Clock:
    """A case's legal clock, as `Seia.Clock`: días hábiles counted before `status` began."""

    elapsed: int
    status: ClockRunning | ClockStopped

    @classmethod
    def start(cls, day: date) -> "Clock":
        """A clock that starts running on `day` (notification), with nothing elapsed."""
        return cls(0, ClockRunning(day))

    def elapsed_at(self, today: date) -> int:
        """The días hábiles elapsed by the end of `today`; a stopped clock does not advance."""
        if isinstance(self.status, ClockRunning):
            return self.elapsed + dias_habiles_between(self.status.since, today)
        return self.elapsed

    def stop(self, day: date, reason: State) -> "Clock | None":
        """Stop a running clock on `day` (that day counts).

        None if it is stopped, `reason` does not stop it, or `day` is before it started running.
        """
        if reason not in CLOCK_STOPPED or not isinstance(self.status, ClockRunning):
            return None
        if day < self.status.since:
            return None
        return Clock(self.elapsed + dias_habiles_between(self.status.since, day), ClockStopped(day, reason))

    def resume(self, day: date) -> "Clock | None":
        """Resume a stopped clock on `day`, counting from the day after.

        None if it runs, or if `day` is before the day it stopped (stopped days would count twice).
        """
        if isinstance(self.status, ClockStopped) and self.status.since <= day:
            return Clock(self.elapsed, ClockRunning(day))
        return None

    def deadline(self, total: int) -> date | None:
        """The last day of a plazo of `total` días hábiles; None while the clock is stopped."""
        if isinstance(self.status, ClockRunning):
            return add_dias_habiles(self.status.since, max(total - self.elapsed, 0))
        return None
