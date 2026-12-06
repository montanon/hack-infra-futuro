"""Phases 0-2 of the generated SEIA kernel: entry, filing, admission, evaluation (HIF-15)."""

import pytest

from platform_api.services import seia_fsm_gen as fsm

A, E, S = fsm.Actor, fsm.Event, fsm.State
DIA = frozenset(
    {"is_dia", "no_art_11_effect", "pac_due", "pac_open", "pac_unopened", "icsara_rounds_left", "participation_closed"}
)
EIA = frozenset(
    {
        "is_eia",
        "pac_due",
        "pac_open",
        "pac_unopened",
        "pcpi_open",
        "indigenous_directly_affected",
        "within_early_termination_window",
    }
)


def run(start: fsm.State, steps: list[tuple[fsm.Event, fsm.Actor]], facts: frozenset[str]) -> fsm.State:
    state = start
    for event, actor in steps:
        result = fsm.transition(state, event, actor, facts)
        assert not isinstance(result, fsm.Rejection), (state, event, actor, result)
        state = result
    return state


def test_a_dia_goes_from_idea_to_the_ice_through_two_icsara_rounds_and_a_requested_pac() -> None:
    steps = [
        (E.ASSESS_LISTED, A.TITULAR),
        (E.FILE_DIA, A.TITULAR),
        (E.ADMIT, A.SEA),
        (E.PUBLISH_RADIO_NOTICES, A.TITULAR),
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
    assert run(S.IDEA, steps, DIA) is S.ICE_ISSUED


def test_an_eia_after_pertinencia_survives_early_termination_on_reposicion() -> None:
    steps = [
        (E.REQUEST_PERTINENCIA, A.TITULAR),
        (E.PERTINENCIA_MUST_ENTER, A.SEA),
        (E.FILE_EIA, A.TITULAR),
        (E.REQUEST_URGENCY, A.TITULAR),
        (E.ADMIT, A.SEA),
        (E.PUBLISH_EXTRACT, A.TITULAR),
        (E.OPEN_PAC, A.SEA),
        (E.OPEN_PCPI, A.SEA),
        (E.TERMINATE_EARLY, A.SEA),
        (E.FILE_REPOSICION, A.TITULAR),
        (E.UPHOLD_REPOSICION, A.SEA),
        (E.CLOSE_PAC, A.SEA),
        (E.CLOSE_PCPI, A.SEA),
    ]
    state = run(S.IDEA, steps, EIA)
    assert fsm.transition(state, E.ISSUE_ICE, A.SEA, EIA | {"participation_closed"}) is S.ICE_ISSUED


def test_a_substantive_adenda_reopens_participation_with_the_clock_stopped() -> None:
    facts = frozenset({"adenda_substantive", "new_round_due"})
    state = fsm.transition(S.ADENDA_REVIEW, E.OPEN_NEW_PARTICIPATION_ROUND, A.SEA, facts)

    assert state is S.NEW_PARTICIPATION_ROUND
    assert state in fsm.CLOCK_STOPPED
    assert fsm.transition(state, E.CLOSE_NEW_PARTICIPATION_ROUND, A.SEA) is S.ADENDA_REVIEW


def test_an_unanswered_icsara_leads_to_the_ice_only_once_participation_has_closed() -> None:
    lapsed = frozenset({"adenda_deadline_lapsed"})

    assert isinstance(fsm.transition(S.AWAITING_ADENDA, E.ADENDA_LAPSED, A.SEA, lapsed), fsm.Rejection)
    closed = lapsed | {"participation_closed"}
    assert fsm.transition(S.AWAITING_ADENDA, E.ADENDA_LAPSED, A.SEA, closed) is S.ICE_ISSUED


def test_a_project_judged_outside_the_seia_can_still_enter_or_be_sent_in() -> None:
    steps = [(E.REQUEST_PERTINENCIA, A.TITULAR), (E.PERTINENCIA_NEED_NOT_ENTER, A.SEA), (E.STAY_OUTSIDE, A.TITULAR)]
    state = run(S.IDEA, steps, frozenset())

    assert state is S.OUTSIDE_SEIA
    assert fsm.transition(state, E.ENTER_VOLUNTARILY, A.TITULAR) is S.TO_BE_FILED
    assert fsm.transition(state, E.SMA_REQUIRES_ENTRY, A.SMA) is S.TO_BE_FILED
    assert fsm.transition(S.IDEA, E.COMPLIANCE_PROGRAMME_SENDS_IN, A.SMA) is S.TO_BE_FILED


@pytest.mark.parametrize(
    "state",
    [
        S.FILED,
        S.ADMITTED,
        S.AWAITING_ADENDA,
        S.ADENDA_REVIEW,
        S.NEW_PARTICIPATION_ROUND,
        S.EARLY_TERMINATED,
        S.REPOSICION_PENDING,
    ],
)
def test_the_proponent_can_withdraw_at_any_point_of_the_procedure(state: fsm.State) -> None:
    assert fsm.transition(state, E.WITHDRAW, A.TITULAR) is S.WITHDRAWN


def test_an_early_termination_nobody_contests_becomes_firm() -> None:
    lapsed = frozenset({"reposicion_period_lapsed"})
    assert fsm.transition(S.EARLY_TERMINATED, E.TERMINATION_FIRM, A.SEA, lapsed) is S.RETURNED


def test_the_clock_stops_while_an_adenda_is_awaited_and_during_a_new_round_only() -> None:
    assert frozenset({S.AWAITING_ADENDA, S.NEW_PARTICIPATION_ROUND}) == fsm.CLOCK_STOPPED


def test_dead_ends_are_terminal() -> None:
    assert {S.INADMISSIBLE, S.RETURNED, S.WITHDRAWN} <= fsm.TERMINAL
    assert S.ICE_ISSUED not in fsm.TERMINAL


@pytest.mark.parametrize(
    ("state", "event", "actor"),
    [
        (S.ADMITTED, E.ISSUE_ICSARA, A.CITIZEN),
        (S.ADMITTED, E.PUBLISH_EXTRACT, A.SEA),
        (S.ADMITTED, E.TERMINATE_EARLY, A.TITULAR),
        (S.ADMITTED, E.NOTIFY_SMA_OF_PAS, A.SEA),
        (S.NOT_REQUIRED, E.SMA_REQUIRES_ENTRY, A.TITULAR),
        (S.REPOSICION_PENDING, E.UPHOLD_REPOSICION, A.TITULAR),
    ],
)
def test_the_wrong_actor_is_rejected_with_the_rows_legal_source(
    state: fsm.State, event: fsm.Event, actor: fsm.Actor
) -> None:
    result = fsm.transition(state, event, actor, frozenset({"is_eia", "is_dia", "within_early_termination_window"}))

    assert isinstance(result, fsm.Rejection)
    assert "may not" in result.reason
    assert result.legal_source


@pytest.mark.parametrize(
    ("state", "event", "actor"),
    [
        (S.ADMITTED, E.FILE_ADENDA, A.TITULAR),
        (S.IDEA, E.ADMIT, A.SEA),
        (S.WITHDRAWN, E.ADMIT, A.SEA),
        (S.INADMISSIBLE, E.WITHDRAW, A.TITULAR),
    ],
)
def test_steps_outside_the_procedure_are_rejected(state: fsm.State, event: fsm.Event, actor: fsm.Actor) -> None:
    result = fsm.transition(state, event, actor)

    assert isinstance(result, fsm.Rejection)
    assert result.legal_source is None


@pytest.mark.parametrize(
    ("state", "event", "actor", "missing"),
    [
        (S.TO_BE_FILED, E.FILE_DIA, A.TITULAR, "no_art_11_effect"),
        (S.ADMITTED, E.ISSUE_ICE, A.SEA, "participation_closed"),
        (S.ADMITTED, E.TERMINATE_EARLY, A.SEA, "within_early_termination_window"),
        (S.ADMITTED, E.OPEN_PAC, A.SEA, "pac_due"),
        (S.FILED, E.REQUEST_URGENCY, A.TITULAR, "is_eia"),
    ],
)
def test_a_step_whose_case_facts_do_not_hold_is_rejected_naming_them(
    state: fsm.State, event: fsm.Event, actor: fsm.Actor, missing: str
) -> None:
    result = fsm.transition(state, event, actor)

    assert isinstance(result, fsm.Rejection)
    assert missing in result.reason


def test_rows_resting_on_inferred_facts_are_flagged() -> None:
    inferred = {row.event for row in fsm.TABLE if row.inferred}
    assert inferred == {
        E.COMPLIANCE_PROGRAMME_SENDS_IN,
        E.COURT_ORDERS_ENTRY,
        E.TERMINATION_FIRM,
        E.PUBLISH_DIA_LIST,
        E.AGENCY_REPORT,
        E.OPEN_PAC,
        E.PAC_PERIOD_ENDS,
        E.OPEN_PCPI,
        E.BECOMES_FIRM,
        E.REOPEN_AFTER_ANNULMENT,
        E.SUPREME_COURT_REJECTS_CASACION,
        E.SUPREME_COURT_UPHOLDS_CASACION,
        E.ORDER_PROVISIONAL_SUSPENSION,
        E.LIFT_PROVISIONAL_SUSPENSION,
        E.REJECT_COMPLIANCE_PROGRAMME,
        E.CONSULTA_REJECTS,
        E.SUE_ON_INVALIDACION,  # Recursos: its reach over an RCA is unverified (ADR-0033)
        E.PAY_FINE_WITH_DISCOUNT,
        E.TRIBUNAL_UPHOLDS_SANCTION,
        E.TRIBUNAL_ANNULS_SANCTION,
    }


@pytest.mark.parametrize("state", [S.ADMITTED, S.AWAITING_ADENDA, S.ADENDA_REVIEW, S.NEW_PARTICIPATION_ROUND])
def test_an_agency_report_is_recorded_in_any_evaluation_state_and_never_moves_the_case(state: fsm.State) -> None:
    # HIF-114: the norms neither allow nor forbid a report while the Adenda is pending or during a
    # new round; a report answers a request and a late one is not considered (Ley 19.300 art. 81 a).
    result = fsm.step(state, E.AGENCY_REPORT, A.OAECA)

    assert isinstance(result, fsm.Transition), result
    assert result.target is state
    assert "RSEIA" in result.legal_source
    assert "9 ter" not in result.legal_source
    assert "107" not in result.legal_source
    # A report while the Adenda is pending or in a new round rests on the norms' silence.
    assert result.inferred is (state in {S.AWAITING_ADENDA, S.NEW_PARTICIPATION_ROUND})


def test_only_an_agency_files_an_agency_report_while_the_adenda_is_pending() -> None:
    assert isinstance(fsm.transition(S.AWAITING_ADENDA, E.AGENCY_REPORT, A.TITULAR), fsm.Rejection)
