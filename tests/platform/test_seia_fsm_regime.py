"""The kernel applies the law in force on each act's date (ADR-0033, HIF-120).

Corpus `seia/appeals-and-rca.md`, "Before Ley 21.850": invalidación (Ley 19.880 art. 53) and
reposición (art. 59) lie against any act and do not suspend it; before Ley 21.850 the decision on
an invalidación could be taken to the Tribunal Ambiental (Ley 20.600 art. 17 N° 8), and art. 20 g's
deemed rejection exists only from it.
"""

from datetime import date

import pytest

from platform_api.services import seia_fsm_gen as fsm

A, E, S = fsm.Actor, fsm.Event, fsm.State
BEFORE, FROM = fsm.LAW_BEFORE_21850, fsm.LAW_FROM_21850


def test_the_regime_is_the_law_in_force_on_the_acts_date() -> None:
    assert fsm.regime_fact(date(2026, 10, 31)) == BEFORE
    assert fsm.regime_fact(date(2026, 11, 1)) == FROM
    assert fsm.regime_fact(date(2020, 4, 12)) == BEFORE  # before the holiday calendar: no clock needed


def test_facts_naming_both_regimes_are_refused_before_any_row() -> None:
    result = fsm.step(
        S.ADMITTED, E.REQUEST_INVALIDACION, A.TITULAR, frozenset({BEFORE, FROM, "within_invalidacion_period"})
    )
    assert isinstance(result, fsm.Rejection)
    assert "both" in result.reason


@pytest.mark.parametrize("state", [S.ADMITTED, S.RCA_FAVOURABLE, S.RECLAMACION_ON_FAVOURABLE, S.RCA_FIRM_FAVOURABLE])
@pytest.mark.parametrize("regime", [BEFORE, FROM])
def test_invalidacion_and_reposicion_lie_in_both_regimes_and_never_move_the_case(state: fsm.State, regime: str) -> None:
    party = frozenset(
        {
            regime,
            "actor_has_standing",
            "within_invalidacion_period",
            "within_reposicion_period",
            "invalidacion_pending",
            "reposicion_pending",
        }
    )
    for event, actor in [
        (E.REQUEST_INVALIDACION, A.CITIZEN),
        (E.OPEN_INVALIDACION, A.SEA),
        (E.REJECT_INVALIDACION, A.SEA),
        (E.FILE_REPOSICION, A.TITULAR),
        (E.FILE_REPOSICION, A.CITIZEN),
        (E.REJECT_REPOSICION, A.SEA),
    ]:
        result = fsm.step(state, event, actor, party)
        assert isinstance(result, fsm.Transition), (state, event, actor, result)
        assert result.target is state


def test_a_third_party_needs_standing_and_the_period() -> None:
    result = fsm.step(
        S.RCA_FAVOURABLE, E.REQUEST_INVALIDACION, A.CITIZEN, frozenset({BEFORE, "within_invalidacion_period"})
    )
    assert isinstance(result, fsm.Rejection)
    assert "actor_has_standing" in result.reason
    result = fsm.step(S.RCA_FAVOURABLE, E.FILE_REPOSICION, A.CITIZEN, frozenset({FROM, "actor_has_standing"}))
    assert isinstance(result, fsm.Rejection)
    assert "within_reposicion_period" in result.reason


def test_the_tribunal_hears_an_invalidacion_decision_only_before_ley_21850() -> None:
    claim = {"actor_has_standing", "actor_requested_invalidacion", "within_court_period"}
    before = fsm.step(S.RCA_FAVOURABLE, E.SUE_ON_INVALIDACION, A.CITIZEN, frozenset(claim | {BEFORE}))
    assert isinstance(before, fsm.Transition)
    assert before.inferred
    after = fsm.step(S.RCA_FAVOURABLE, E.SUE_ON_INVALIDACION, A.CITIZEN, frozenset(claim | {FROM}))
    assert isinstance(after, fsm.Rejection)
    assert BEFORE in after.reason


def test_deemed_rejection_exists_only_from_ley_21850() -> None:
    lapsed = {"decision_period_lapsed", "decision_requested"}
    after = fsm.step(S.RECLAMACION_ON_FAVOURABLE, E.DEEMED_REJECTION, A.CLOCK, frozenset(lapsed | {FROM}))
    assert isinstance(after, fsm.Transition)
    assert after.target is S.DECIDED_ON_FAVOURABLE
    before = fsm.step(S.RECLAMACION_ON_FAVOURABLE, E.DEEMED_REJECTION, A.CLOCK, frozenset(lapsed | {BEFORE}))
    assert isinstance(before, fsm.Rejection)


def test_early_termination_keeps_its_own_reposicion() -> None:
    result = fsm.step(S.EARLY_TERMINATED, E.FILE_REPOSICION, A.TITULAR, frozenset({FROM, "within_reposicion_period"}))
    assert isinstance(result, fsm.Transition)
    assert result.target is S.REPOSICION_PENDING
