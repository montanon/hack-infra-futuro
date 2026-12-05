"""Phases 0-2 of the generated SEIA kernel: entry, filing, admission, evaluation (HIF-7)."""

import pytest

from app.services import seia_fsm_gen as fsm

A, E, S = fsm.Actor, fsm.Event, fsm.State


def run(start: fsm.State, steps: list[tuple[fsm.Event, fsm.Actor]]) -> fsm.State:
    state = start
    for event, actor in steps:
        result = fsm.transition(state, event, actor)
        assert not isinstance(result, fsm.Rejection), (state, event, actor, result)
        state = result
    return state


def test_a_dia_goes_from_idea_to_the_ice_through_two_icsara_rounds_and_a_requested_pac() -> None:
    steps = [
        (E.ASSESS_LISTED, A.TITULAR),
        (E.FILE_DIA, A.TITULAR),
        (E.ADMIT, A.SEA),
        (E.PUBLISH_DIA_LIST, A.SEA),
        (E.REQUEST_PAC, A.CITIZEN),
        (E.OPEN_PAC, A.SEA),
        (E.AGENCY_REPORT, A.OAECA),
        (E.ISSUE_ICSARA, A.SEA),
        (E.FILE_ADENDA, A.TITULAR),
        (E.ISSUE_ICSARA, A.SEA),
        (E.FILE_ADENDA, A.TITULAR),
        (E.CLOSE_PAC, A.SEA),
        (E.ISSUE_ICE, A.SEA),
    ]
    assert run(S.IDEA, steps) is S.ICE_ISSUED


def test_an_eia_after_pertinencia_survives_early_termination_on_reposicion() -> None:
    steps = [
        (E.REQUEST_PERTINENCIA, A.TITULAR),
        (E.PERTINENCIA_MUST_ENTER, A.SEA),
        (E.FILE_EIA, A.TITULAR),
        (E.ADMIT, A.SEA),
        (E.PUBLISH_EXTRACT, A.TITULAR),
        (E.OPEN_PAC, A.SEA),
        (E.OPEN_PCPI, A.SEA),
        (E.TERMINATE_EARLY, A.SEA),
        (E.FILE_REPOSICION, A.TITULAR),
        (E.UPHOLD_REPOSICION, A.SEA),
        (E.CLOSE_PAC, A.SEA),
        (E.CLOSE_PCPI, A.SEA),
        (E.ISSUE_ICE, A.SEA),
    ]
    assert run(S.IDEA, steps) is S.ICE_ISSUED


def test_a_project_outside_the_seia_can_be_required_to_enter_by_the_sma() -> None:
    steps = [(E.ASSESS_NOT_LISTED, A.TITULAR), (E.STAY_OUTSIDE, A.TITULAR), (E.SMA_REQUIRES_ENTRY, A.SMA)]
    assert run(S.IDEA, steps) is S.TO_BE_FILED


def test_the_proponent_can_withdraw_while_the_clock_is_stopped() -> None:
    assert fsm.transition(S.AWAITING_ADENDA, E.WITHDRAW, A.TITULAR) is S.WITHDRAWN


def test_the_clock_is_stopped_only_while_an_adenda_is_awaited() -> None:
    assert frozenset({S.AWAITING_ADENDA}) == fsm.CLOCK_STOPPED


def test_dead_ends_are_terminal() -> None:
    assert {S.INADMISSIBLE, S.RETURNED, S.WITHDRAWN} <= fsm.TERMINAL
    assert S.ICE_ISSUED not in fsm.TERMINAL


@pytest.mark.parametrize(
    ("state", "event", "actor"),
    [
        (S.ADMITTED, E.ISSUE_ICSARA, A.CITIZEN),
        (S.ADMITTED, E.FILE_ADENDA, A.TITULAR),
        (S.IDEA, E.ADMIT, A.SEA),
        (S.WITHDRAWN, E.ADMIT, A.SEA),
    ],
)
def test_steps_outside_the_law_are_rejected(state: fsm.State, event: fsm.Event, actor: fsm.Actor) -> None:
    assert isinstance(fsm.transition(state, event, actor), fsm.Rejection)


def test_case_facts_the_service_must_check_are_named_guards() -> None:
    guards = {(row.event, row.guard) for row in fsm.TABLE}

    assert (E.FILE_DIA, "no_art_11_effect") in guards
    assert (E.TERMINATE_EARLY, "within_early_termination_window") in guards
    assert (E.ISSUE_ICE, "participation_closed") in guards
