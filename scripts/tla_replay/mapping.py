"""Spec name -> kernel name, for every name specs/seia_procedure/SeiaProcedure.tla defines (HIF-21).

The spec writes `st` with the kernel's State names and `last` with its Event and Actor names, so
the mapping is the identity, spelled out so that a name added to the spec fails a test until it
is mapped here, listed as a spec-level step the kernel does not take, or listed as a value of a
spec-only variable.
"""

import re
from collections.abc import Iterable, Mapping

from platform_api.services.seia_fsm_gen import Actor, Event, State

STATES: Mapping[str, State] = {
    "filed": State.FILED,
    "inadmissible": State.INADMISSIBLE,
    "admitted": State.ADMITTED,
    "awaiting_adenda": State.AWAITING_ADENDA,
    "adenda_review": State.ADENDA_REVIEW,
    "new_participation_round": State.NEW_PARTICIPATION_ROUND,
    "withdrawn": State.WITHDRAWN,
    "ice_issued": State.ICE_ISSUED,
    "awaiting_permit": State.AWAITING_PERMIT,
    "delay_denounced": State.DELAY_DENOUNCED,
    "deemed_approved": State.DEEMED_APPROVED,
    "rca_favourable": State.RCA_FAVOURABLE,
    "rca_unfavourable": State.RCA_UNFAVOURABLE,
    "reclamacion_on_favourable": State.RECLAMACION_ON_FAVOURABLE,
    "reclamacion_on_unfavourable": State.RECLAMACION_ON_UNFAVOURABLE,
    "decided_on_favourable": State.DECIDED_ON_FAVOURABLE,
    "decided_on_unfavourable": State.DECIDED_ON_UNFAVOURABLE,
    "reversed_to_favourable": State.REVERSED_TO_FAVOURABLE,
    "reversed_to_unfavourable": State.REVERSED_TO_UNFAVOURABLE,
    "tribunal_on_favourable": State.TRIBUNAL_ON_FAVOURABLE,
    "tribunal_on_unfavourable": State.TRIBUNAL_ON_UNFAVOURABLE,
    "sentenced_on_favourable": State.SENTENCED_ON_FAVOURABLE,
    "sentenced_on_unfavourable": State.SENTENCED_ON_UNFAVOURABLE,
    "annulled_on_favourable": State.ANNULLED_ON_FAVOURABLE,
    "annulled_on_unfavourable": State.ANNULLED_ON_UNFAVOURABLE,
    "cassation_on_favourable": State.CASSATION_ON_FAVOURABLE,
    "cassation_on_unfavourable": State.CASSATION_ON_UNFAVOURABLE,
    "cassation_on_annulment_favourable": State.CASSATION_ON_ANNULMENT_FAVOURABLE,
    "cassation_on_annulment_unfavourable": State.CASSATION_ON_ANNULMENT_UNFAVOURABLE,
    "rca_firm_favourable": State.RCA_FIRM_FAVOURABLE,
    "rca_firm_unfavourable": State.RCA_FIRM_UNFAVOURABLE,
}

EVENTS: Mapping[str, Event] = {
    "file_dia": Event.FILE_DIA,
    "file_eia": Event.FILE_EIA,
    "admit": Event.ADMIT,
    "declare_inadmissible": Event.DECLARE_INADMISSIBLE,
    "agency_report": Event.AGENCY_REPORT,
    "request_pac": Event.REQUEST_PAC,
    "open_pac": Event.OPEN_PAC,
    "close_pac": Event.CLOSE_PAC,
    "open_pcpi": Event.OPEN_PCPI,
    "close_pcpi": Event.CLOSE_PCPI,
    "issue_icsara": Event.ISSUE_ICSARA,
    "file_adenda": Event.FILE_ADENDA,
    "adenda_lapsed": Event.ADENDA_LAPSED,
    "open_new_participation_round": Event.OPEN_NEW_PARTICIPATION_ROUND,
    "close_new_participation_round": Event.CLOSE_NEW_PARTICIPATION_ROUND,
    "issue_ice": Event.ISSUE_ICE,
    "withdraw": Event.WITHDRAW,
    "qualify_favourably": Event.QUALIFY_FAVOURABLY,
    "qualify_unfavourably": Event.QUALIFY_UNFAVOURABLY,
    "require_sectoral_permit": Event.REQUIRE_SECTORAL_PERMIT,
    "issue_required_permit": Event.ISSUE_REQUIRED_PERMIT,
    "permit_deemed_granted": Event.PERMIT_DEEMED_GRANTED,
    "denounce_delay": Event.DENOUNCE_DELAY,
    "certify_deemed_approval": Event.CERTIFY_DEEMED_APPROVAL,
    "file_reclamacion": Event.FILE_RECLAMACION,
    "becomes_firm": Event.BECOMES_FIRM,
    "reject_reclamacion": Event.REJECT_RECLAMACION,
    "uphold_reclamacion_modifying": Event.UPHOLD_RECLAMACION_MODIFYING,
    "uphold_reclamacion_reversing": Event.UPHOLD_RECLAMACION_REVERSING,
    "deemed_rejection": Event.DEEMED_REJECTION,
    "sue_in_tribunal": Event.SUE_IN_TRIBUNAL,
    "grant_injunction": Event.GRANT_INJUNCTION,
    "appeal_interlocutory": Event.APPEAL_INTERLOCUTORY,
    "court_of_appeals_rules": Event.COURT_OF_APPEALS_RULES,
    "tribunal_confirms": Event.TRIBUNAL_CONFIRMS,
    "tribunal_annuls": Event.TRIBUNAL_ANNULS,
    "file_casacion": Event.FILE_CASACION,
    "supreme_court_rejects_casacion": Event.SUPREME_COURT_REJECTS_CASACION,
    "supreme_court_upholds_casacion": Event.SUPREME_COURT_UPHOLDS_CASACION,
    "reopen_after_annulment": Event.REOPEN_AFTER_ANNULMENT,
}

ACTORS: Mapping[str, Actor] = {
    "titular": Actor.TITULAR,
    "sea": Actor.SEA,
    "oaeca": Actor.OAECA,
    "citizen": Actor.CITIZEN,
    "court": Actor.COURT,
    "ministers": Actor.MINISTERS,
    "clock": Actor.CLOCK,
}

# Steps the spec takes with last.kernel = FALSE: the kernel has no event for them, so the replay
# skips them (SeiaProcedure.tla header). Both are the kernel gap HIF-101 closes.
SKIPPED_EVENTS: Mapping[str, str] = {
    "report_deadline_lapses": (
        "HIF-101: an agency's report deadline passing is a fact the clock knows (HIF-18), not a kernel event"
    ),
    "deem_report": "HIF-101: the kernel has no deemed-report rule (Ley 19.300 art. 81 a)",
}

# Values of spec-only variables (clock, reports, pac, pcpi, interloc) and the RCA directions the
# appeal states are built from (Dirs); they name no kernel State, Event or Actor.
SPEC_VALUES: frozenset[str] = frozenset(
    {"off", "running", "stopped", "pending", "overdue", "reported", "deemed", "na", "due", "open", "closed"}
    | {"none", "ruled", "favourable", "unfavourable"}
)
DIRECTIONS = ("favourable", "unfavourable")

_BLOCK_COMMENT = re.compile(r"\(\*.*?\*\)", re.DOTALL)
_LINE_COMMENT = re.compile(r"\\\*.*$", re.MULTILINE)
_STRING = re.compile(r'"([^"]*)"')


def spec_names(tla: str) -> set[str]:
    """Every string the spec module uses outside comments; a prefix such as "rca_" stands for
    its two appeal tracks (Track(prefix) in the spec), "rca_favourable" and "rca_unfavourable"."""
    code = _LINE_COMMENT.sub("", _BLOCK_COMMENT.sub("", tla))
    names: set[str] = set()
    for literal in _STRING.findall(code):
        if literal.endswith("_"):
            names.update(literal + d for d in DIRECTIONS)
        else:
            names.add(literal)
    return names


def unmapped(names: Iterable[str]) -> set[str]:
    """The names with no kernel mapping, no stated skip and no place among the spec-only values."""
    known = STATES.keys() | EVENTS.keys() | ACTORS.keys() | SKIPPED_EVENTS.keys() | SPEC_VALUES
    return set(names) - known
