"""Two bugs the demo rehearsal found (HIF-168).

1. `close_pac` stayed offered once the PAC was closed: it was a guard-free self-loop. It now needs
   `pac_open`, derived from the case's history like `participation_closed`.
2. Some legal sources carried English notes into the Spanish UI. A legal source is the citation
   only; the notes live in the Lean comments.
"""

import re

from hif_db.models import CaseEvent
from platform_api.services import cases
from platform_api.services import seia_fsm_gen as fsm

E, A, S = fsm.Event, fsm.Actor, fsm.State
EIA, DIA = frozenset({"is_eia"}), frozenset({"is_dia"})


def log(*events: str) -> list[CaseEvent]:
    return [
        CaseEvent(seq=n, kind="step", event=e, from_state="admitted", kernel_sha256="k", idempotency_key=f"k{n}")
        for n, e in enumerate(events, start=1)
    ]


def sea_may_close_pac(history: list[CaseEvent], facts: frozenset[str]) -> bool:
    known = cases.guard_facts(history, facts, on=cases.legal_day(None))
    rows = [e for e in cases.enabled_events(S.ADENDA_REVIEW, A.SEA, known) if e.event is E.CLOSE_PAC]
    return [r.missing_guards for r in rows] == [()]


def test_the_sea_may_close_an_open_pac() -> None:
    assert sea_may_close_pac(log("issue_icsara", "file_adenda"), EIA)
    assert sea_may_close_pac(log("open_pac", "issue_icsara", "file_adenda"), DIA)


def test_close_pac_is_not_offered_once_the_pac_is_closed() -> None:
    assert not sea_may_close_pac(log("issue_icsara", "file_adenda", "close_pac"), EIA)


def test_close_pac_is_not_offered_to_a_dia_that_never_had_a_pac() -> None:
    assert not sea_may_close_pac(log("issue_icsara", "file_adenda"), DIA)


def test_the_kernel_refuses_close_pac_without_an_open_pac() -> None:
    assert isinstance(fsm.step(S.ADENDA_REVIEW, E.CLOSE_PAC, A.SEA, frozenset()), fsm.Rejection)
    assert isinstance(fsm.step(S.ADENDA_REVIEW, E.CLOSE_PAC, A.SEA, frozenset({"pac_open"})), fsm.Transition)


def test_a_caller_cannot_assert_pac_open() -> None:
    assert "pac_open" not in cases.guard_facts(log("close_pac"), EIA | {"pac_open"}, on=cases.legal_day(None))


ENGLISH = re.compile(
    r"\b(the|norms|silent|state|fix|start|court|ruling|compliance|programme|phase|before|after|only)\b"
)


def test_every_legal_source_is_a_citation_with_no_english_note() -> None:
    leaks = sorted({t.legal_source for t in fsm.TABLE if ENGLISH.search(t.legal_source)})
    assert leaks == []


def offered(history: list[CaseEvent], facts: frozenset[str]) -> list[fsm.Event]:
    known = cases.guard_facts(history, facts, on=cases.legal_day(None))
    return [e.event for e in cases.offered_events(S.ADENDA_REVIEW, A.SEA, known)]


def test_the_case_view_does_not_offer_closing_a_closed_pac() -> None:
    # The evaluador's moves come from offered_events: a closed PAC has nothing to close, so no button.
    assert E.CLOSE_PAC in offered(log("issue_icsara", "file_adenda"), EIA)
    assert E.CLOSE_PAC not in offered(log("issue_icsara", "file_adenda", "close_pac"), EIA)


def test_the_case_view_still_offers_a_move_the_kernel_would_refuse_for_another_reason() -> None:
    # The ICE waits for participation to close: shown with what is missing, so the refusal is explained.
    assert E.ISSUE_ICE in offered(log("issue_icsara", "file_adenda"), EIA)


# Rehearsal 3: two more moves offered with nothing to act on.
EIA_PCPI = EIA | {"indigenous_directly_affected"}


def test_open_pac_is_not_offered_once_the_pac_is_closed() -> None:
    assert E.OPEN_PAC not in offered(log("issue_icsara", "file_adenda", "close_pac"), DIA | {"pac_due"})


def test_open_pac_is_not_offered_while_the_pac_is_open() -> None:
    assert E.OPEN_PAC not in offered(log("issue_icsara", "file_adenda"), EIA)


def test_open_pac_is_not_offered_to_a_dia_with_no_pac_order() -> None:
    # open_pac needs the order (`pac_due`), which no request can give: offered, it could only be refused.
    assert E.OPEN_PAC not in offered(log("issue_icsara", "file_adenda"), DIA)


def test_an_ordered_dia_pac_counts_as_open_so_it_is_closed_not_opened() -> None:
    # #179: a DIA's ordered PAC (pac_due) is open from the order, as an EIA's is from admission. The
    # view offers closing it, not opening it again; the kernel still admits the one opening step, as
    # the TLA spec's OpenPac from pac = "due" does, for a record that registers it.
    moves = offered(log("issue_icsara", "file_adenda"), DIA | {"pac_due"})
    assert E.CLOSE_PAC in moves
    assert E.OPEN_PAC not in moves


def test_close_pcpi_is_offered_only_while_a_pcpi_is_open_or_due() -> None:
    assert E.CLOSE_PCPI in offered(log("issue_icsara", "file_adenda"), EIA_PCPI)
    assert E.CLOSE_PCPI not in offered(log("issue_icsara", "file_adenda", "close_pcpi"), EIA_PCPI)
    assert E.CLOSE_PCPI not in offered(log("issue_icsara", "file_adenda"), EIA)


def test_the_kernel_refuses_both_with_nothing_to_act_on() -> None:
    assert isinstance(fsm.step(S.ADENDA_REVIEW, E.CLOSE_PCPI, A.SEA, frozenset()), fsm.Rejection)
    dia = frozenset({"is_dia", "pac_due"})
    assert isinstance(fsm.step(S.ADENDA_REVIEW, E.OPEN_PAC, A.SEA, dia), fsm.Rejection)
    assert isinstance(fsm.step(S.ADENDA_REVIEW, E.OPEN_PAC, A.SEA, dia | {"pac_unopened"}), fsm.Transition)


def test_a_caller_cannot_assert_the_new_derived_facts() -> None:
    known = cases.guard_facts(
        log("close_pac", "close_pcpi"), EIA | {"pac_unopened", "pcpi_open"}, on=cases.legal_day(None)
    )
    assert not known & {"pac_unopened", "pcpi_open"}


# Rehearsal 4 (#174's recursos): a decision needs a recurso waiting for one.
def offered_in(state: fsm.State, history: list[CaseEvent], facts: frozenset[str]) -> list[fsm.Event]:
    known = cases.guard_facts(history, facts, on=cases.legal_day(None))
    return [e.event for e in cases.offered_events(state, A.SEA, known)]


def test_no_recurso_decision_is_offered_with_no_recurso_pending() -> None:
    moves = offered_in(S.ADMITTED, log(), EIA)
    assert not {E.OPEN_INVALIDACION, E.REJECT_INVALIDACION, E.REJECT_REPOSICION} & set(moves)


def test_an_invalidacion_requested_can_be_opened_and_decided_once() -> None:
    assert {E.OPEN_INVALIDACION, E.REJECT_INVALIDACION} <= set(offered_in(S.ADMITTED, log("request_invalidacion"), EIA))
    decided = offered_in(S.ADMITTED, log("request_invalidacion", "reject_invalidacion"), EIA)
    assert not {E.OPEN_INVALIDACION, E.REJECT_INVALIDACION} & set(decided)


def test_a_reposicion_filed_can_be_decided_once() -> None:
    assert E.REJECT_REPOSICION in offered_in(S.ADMITTED, log("file_reposicion"), EIA)
    assert E.REJECT_REPOSICION not in offered_in(S.ADMITTED, log("file_reposicion", "reject_reposicion"), EIA)


def test_a_caller_cannot_assert_a_pending_recurso() -> None:
    assert not cases.guard_facts(
        log(), EIA | {"invalidacion_pending", "reposicion_pending"}, on=cases.legal_day(None)
    ) & {
        "invalidacion_pending",
        "reposicion_pending",
    }
