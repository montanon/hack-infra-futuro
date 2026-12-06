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


ENGLISH = re.compile(r"\b(the|norms|silent|state|fix|start|court|ruling|compliance|programme|phase)\b")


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
