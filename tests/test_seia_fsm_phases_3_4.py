"""Phases 3-4 of the generated SEIA kernel: qualification, positive silence, appeals and courts."""

import pytest

from app.services import seia_fsm_gen as fsm

A, E, S = fsm.Actor, fsm.Event, fsm.State


def run(start: fsm.State, steps: list[tuple[fsm.Event, fsm.Actor]], facts: frozenset[str]) -> fsm.State:
    state = start
    for event, actor in steps:
        result = fsm.transition(state, event, actor, facts)
        assert not isinstance(result, fsm.Rejection), (state, event, actor, result)
        state = result
    return state


def test_a_favourable_rca_nobody_challenges_becomes_firm_with_its_permits_granted() -> None:
    facts = frozenset({"pas_requested", "pas_environmental_only", "reclamacion_period_lapsed"})
    steps = [
        (E.REQUIRE_SECTORAL_PERMIT, A.SEA),
        (E.ISSUE_REQUIRED_PERMIT, A.OAECA),
        (E.QUALIFY_WITH_CONDITIONS, A.SEA),
        (E.GRANT_PAS_ENVIRONMENTAL, A.OAECA),
        (E.BECOMES_FIRM, A.CLOCK),
    ]
    assert run(S.ICE_ISSUED, steps, facts) is S.RCA_FIRM_FAVOURABLE


def test_a_delay_denounced_and_left_unanswered_5_dias_is_a_deemed_approval() -> None:
    facts = frozenset({"decision_period_lapsed", "denuncia_plus_5_dias"})
    steps = [(E.DENOUNCE_DELAY, A.TITULAR), (E.CERTIFY_DEEMED_APPROVAL, A.SEA)]

    assert run(S.ICE_ISSUED, steps, facts) is S.DEEMED_APPROVED


def test_no_deemed_approval_without_the_denuncia_or_before_5_dias() -> None:
    assert isinstance(
        fsm.transition(S.ICE_ISSUED, E.CERTIFY_DEEMED_APPROVAL, A.SEA, frozenset({"denuncia_plus_5_dias"})),
        fsm.Rejection,
    )
    early = fsm.transition(S.DELAY_DENOUNCED, E.CERTIFY_DEEMED_APPROVAL, A.SEA)
    assert isinstance(early, fsm.Rejection)
    assert "denuncia_plus_5_dias" in early.reason


def test_an_eia_rejected_then_upheld_by_the_comite_de_ministros_ends_favourable() -> None:
    facts = frozenset({"is_eia", "within_reclamacion_period", "court_period_lapsed"})
    steps = [
        (E.QUALIFY_UNFAVOURABLY, A.SEA),
        (E.FILE_RECLAMACION, A.TITULAR),
        (E.UPHOLD_RECLAMACION_REVERSING, A.MINISTERS),
        (E.BECOMES_FIRM, A.CLOCK),
    ]
    assert run(S.ICE_ISSUED, steps, facts) is S.RCA_FIRM_FAVOURABLE


def test_a_third_party_takes_a_favourable_dia_to_the_tribunal_and_the_corte_suprema() -> None:
    facts = frozenset(
        {
            "is_dia",
            "has_standing",
            "within_reclamacion_period",
            "filed_reclamacion",
            "within_court_period",
            "within_casacion_period",
        }
    )
    steps = [
        (E.QUALIFY_FAVOURABLY, A.SEA),
        (E.FILE_RECLAMACION, A.CITIZEN),
        (E.REJECT_RECLAMACION, A.SEA),
        (E.SUE_IN_TRIBUNAL, A.CITIZEN),
        (E.GRANT_INJUNCTION, A.COURT),
        (E.APPEAL_INTERLOCUTORY, A.TITULAR),
        (E.TRIBUNAL_CONFIRMS, A.COURT),
        (E.FILE_CASACION, A.CITIZEN),
        (E.SUPREME_COURT_REJECTS_CASACION, A.COURT),
    ]
    assert run(S.ICE_ISSUED, steps, facts) is S.RCA_FIRM_FAVOURABLE


def test_an_unanswered_reclamacion_is_deemed_rejected_once_a_decision_was_asked_for() -> None:
    lapsed = frozenset({"decision_period_lapsed"})
    assert isinstance(fsm.transition(S.RECLAMACION_ON_FAVOURABLE, E.DEEMED_REJECTION, A.CLOCK, lapsed), fsm.Rejection)
    asked = lapsed | {"decision_requested"}
    assert fsm.transition(S.RECLAMACION_ON_FAVOURABLE, E.DEEMED_REJECTION, A.CLOCK, asked) is S.DECIDED_ON_FAVOURABLE


def test_a_firm_unfavourable_rca_allows_a_new_filing() -> None:
    assert fsm.transition(S.RCA_FIRM_UNFAVOURABLE, E.FILE_ANEW, A.TITULAR) is S.TO_BE_FILED


@pytest.mark.parametrize(
    ("actor", "facts", "missing"),
    [(A.MINISTERS, frozenset({"is_dia"}), "is_eia"), (A.SEA, frozenset({"is_eia"}), "is_dia")],
)
def test_the_reclamacion_is_decided_by_the_body_the_instrument_names(
    actor: fsm.Actor, facts: frozenset[str], missing: str
) -> None:
    result = fsm.transition(S.RECLAMACION_ON_UNFAVOURABLE, E.REJECT_RECLAMACION, actor, facts)

    assert isinstance(result, fsm.Rejection)
    assert missing in result.reason


@pytest.mark.parametrize(
    ("state", "event", "actor"),
    [
        (S.ICE_ISSUED, E.QUALIFY_FAVOURABLY, A.TITULAR),
        (S.TRIBUNAL_ON_FAVOURABLE, E.TRIBUNAL_CONFIRMS, A.SEA),
        (S.RCA_FAVOURABLE, E.GRANT_PAS_MIXED, A.SEA),
    ],
)
def test_the_wrong_actor_is_rejected_with_the_rows_legal_source(
    state: fsm.State, event: fsm.Event, actor: fsm.Actor
) -> None:
    result = fsm.transition(state, event, actor)

    assert isinstance(result, fsm.Rejection)
    assert "may not" in result.reason
    assert result.legal_source


def test_a_third_party_without_standing_cannot_file_a_reclamacion() -> None:
    result = fsm.transition(S.RCA_FAVOURABLE, E.FILE_RECLAMACION, A.CITIZEN, frozenset({"within_reclamacion_period"}))

    assert isinstance(result, fsm.Rejection)
    assert "has_standing" in result.reason


@pytest.mark.parametrize(
    ("state", "event", "actor"),
    [
        (S.RCA_UNFAVOURABLE, E.GRANT_PAS_ENVIRONMENTAL, A.OAECA),
        (S.ADMITTED, E.QUALIFY_FAVOURABLY, A.SEA),
        (S.DECIDED_ON_FAVOURABLE, E.FILE_RECLAMACION, A.TITULAR),
    ],
)
def test_steps_the_procedure_does_not_have_here_are_rejected(
    state: fsm.State, event: fsm.Event, actor: fsm.Actor
) -> None:
    result = fsm.transition(
        state, event, actor, frozenset({"pas_requested", "pas_environmental_only", "within_reclamacion_period"})
    )

    assert isinstance(result, fsm.Rejection)
    assert result.legal_source is None
