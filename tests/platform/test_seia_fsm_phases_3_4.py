"""Phases 3-4 of the generated SEIA kernel: qualification, positive silence, appeals and courts."""

import pytest

from platform_api.services import seia_fsm_gen as fsm

A, E, S = fsm.Actor, fsm.Event, fsm.State


def run(start: fsm.State, steps: list[tuple[fsm.Event, fsm.Actor]], facts: frozenset[str]) -> fsm.State:
    state = start
    for event, actor in steps:
        result = fsm.transition(state, event, actor, facts)
        assert not isinstance(result, fsm.Rejection), (state, event, actor, result)
        state = result
    return state


def test_a_favourable_rca_nobody_challenges_becomes_firm_with_its_permits_granted() -> None:
    facts = frozenset({"pas_requested", "pas_environmental_only", "rca_not_suspended", "reclamacion_period_lapsed"})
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
            "actor_has_standing",
            "within_reclamacion_period",
            "actor_filed_reclamacion",
            "within_interlocutory_period",
            "injunction_within_6_months",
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
    lapsed = frozenset({"decision_period_lapsed", fsm.LAW_FROM_21850})  # art. 20 g exists from Ley 21.850 (ADR-0033)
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
    assert "actor_has_standing" in result.reason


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


def test_a_reversal_takes_effect_only_once_the_court_deadline_has_passed() -> None:
    facts = frozenset({"is_dia", "pas_requested", "pas_environmental_only", "rca_not_suspended"})
    state = fsm.transition(S.RECLAMACION_ON_UNFAVOURABLE, E.UPHOLD_RECLAMACION_REVERSING, A.SEA, facts)

    assert state is S.REVERSED_TO_FAVOURABLE
    assert isinstance(fsm.transition(state, E.GRANT_PAS_ENVIRONMENTAL, A.OAECA, facts), fsm.Rejection)
    firm = fsm.transition(state, E.BECOMES_FIRM, A.CLOCK, frozenset({"court_period_lapsed"}))
    assert firm is S.RCA_FIRM_FAVOURABLE
    assert fsm.transition(firm, E.GRANT_PAS_ENVIRONMENTAL, A.OAECA, facts) is firm


def test_no_permit_is_granted_under_an_annulled_rca_and_the_reclamacion_is_decided_again() -> None:
    facts = frozenset({"pas_requested", "pas_mixed", "rca_not_suspended", "casacion_period_lapsed"})
    state = fsm.transition(S.TRIBUNAL_ON_FAVOURABLE, E.TRIBUNAL_ANNULS, A.COURT)

    assert state is S.ANNULLED_ON_FAVOURABLE
    assert isinstance(fsm.transition(state, E.GRANT_PAS_MIXED, A.OAECA, facts), fsm.Rejection)
    assert fsm.transition(state, E.REOPEN_AFTER_ANNULMENT, A.SEA, facts) is S.RECLAMACION_ON_FAVOURABLE


def test_a_mixed_permit_is_granted_under_a_favourable_rca_unless_it_is_suspended() -> None:
    facts = frozenset({"pas_requested", "pas_mixed"})

    assert isinstance(fsm.transition(S.RCA_FAVOURABLE, E.GRANT_PAS_MIXED, A.OAECA, facts), fsm.Rejection)
    in_force = facts | {"rca_not_suspended"}
    assert fsm.transition(S.RCA_FAVOURABLE, E.GRANT_PAS_MIXED, A.OAECA, in_force) is S.RCA_FAVOURABLE


def test_after_a_denuncia_the_sea_may_decide_only_within_the_5_dias() -> None:
    late = fsm.transition(S.DELAY_DENOUNCED, E.QUALIFY_UNFAVOURABLY, A.SEA, frozenset({"denuncia_plus_5_dias"}))
    assert isinstance(late, fsm.Rejection)
    assert "within_5_dias_of_denuncia" in late.reason
    on_time = frozenset({"within_5_dias_of_denuncia"})
    assert fsm.transition(S.DELAY_DENOUNCED, E.QUALIFY_UNFAVOURABLY, A.SEA, on_time) is S.RCA_UNFAVOURABLE


def test_a_missing_permit_is_deemed_granted_but_the_art_161_pronouncement_is_not() -> None:
    lapsed = frozenset({"permit_period_lapsed"})
    assert fsm.transition(S.AWAITING_PERMIT, E.PERMIT_DEEMED_GRANTED, A.CLOCK, lapsed) is S.ICE_ISSUED
    pronouncement = lapsed | {"art_161_pronouncement"}
    assert fsm.transition(S.AWAITING_PERMIT, E.PROCEED_WITHOUT_PRONOUNCEMENT, A.SEA, pronouncement) is S.ICE_ISSUED
    assert isinstance(fsm.transition(S.AWAITING_PERMIT, E.PROCEED_WITHOUT_PRONOUNCEMENT, A.SEA, lapsed), fsm.Rejection)


def test_standing_and_terms_bind_interlocutory_appeals_and_injunctions() -> None:
    term = frozenset({"within_interlocutory_period"})
    no_standing = fsm.transition(S.TRIBUNAL_ON_FAVOURABLE, E.APPEAL_INTERLOCUTORY, A.CITIZEN, term)
    assert isinstance(no_standing, fsm.Rejection)
    assert "actor_has_standing" in no_standing.reason
    late = fsm.transition(S.TRIBUNAL_ON_FAVOURABLE, E.APPEAL_INTERLOCUTORY, A.TITULAR)
    assert isinstance(late, fsm.Rejection)
    assert isinstance(fsm.transition(S.TRIBUNAL_ON_FAVOURABLE, E.GRANT_INJUNCTION, A.COURT), fsm.Rejection)


def test_a_party_who_did_not_file_the_reclamacion_cannot_sue() -> None:
    facts = frozenset({"actor_has_standing", "within_court_period"})
    result = fsm.transition(S.DECIDED_ON_FAVOURABLE, E.SUE_IN_TRIBUNAL, A.CITIZEN, facts)

    assert isinstance(result, fsm.Rejection)
    assert "actor_filed_reclamacion" in result.reason


def test_rows_resting_on_inferred_facts_in_phases_3_4_are_the_court_states_exits() -> None:
    inferred = {
        (row.source, row.event)
        for row in fsm.TABLE
        if row.inferred
        and row.event is not E.SUE_ON_INVALIDACION  # a recurso in any state (Recursos)
        and row.source.value.startswith(("sentenced", "annulled", "cassation"))
    }
    assert len(inferred) == 12


def test_a_reversal_taken_to_the_tribunal_is_not_in_force_until_it_takes_effect() -> None:
    sued = fsm.transition(
        S.REVERSED_TO_UNFAVOURABLE,
        E.SUE_IN_TRIBUNAL,
        A.CITIZEN,
        frozenset({"actor_has_standing", "actor_filed_reclamacion", "within_court_period"}),
    )
    assert sued is S.TRIBUNAL_ON_UNFAVOURABLE

    pending = fsm.transition(sued, E.DENY_RELATED_PERMITS, A.OAECA, frozenset({"rca_not_suspended"}))
    assert isinstance(pending, fsm.Rejection)
    assert "reversal_in_effect" in pending.reason


def test_no_permit_is_denied_while_an_injunction_suspends_the_rca() -> None:
    result = fsm.transition(S.RCA_UNFAVOURABLE, E.DENY_RELATED_PERMITS, A.OAECA)

    assert isinstance(result, fsm.Rejection)
    assert "rca_not_suspended" in result.reason
    unsuspended = frozenset({"rca_not_suspended"})
    assert fsm.transition(S.RCA_UNFAVOURABLE, E.DENY_RELATED_PERMITS, A.OAECA, unsuspended) is S.RCA_UNFAVOURABLE


# HIF-116: the agencies' visación of an EIA's ICE (RSEIA art. 44; corpus seia/agency-reports.md).
EIA_FACTS = frozenset({"is_eia"})


@pytest.mark.parametrize("state", [fsm.State.ICE_ISSUED, fsm.State.AWAITING_PERMIT, fsm.State.DELAY_DENOUNCED])
def test_an_agency_visas_an_eias_ice_without_moving_the_case(state: fsm.State) -> None:
    result = fsm.step(state, fsm.Event.VISA_ICE, fsm.Actor.OAECA, EIA_FACTS)

    assert isinstance(result, fsm.Transition), result
    assert result.target is state
    assert result.legal_source == "RSEIA art. 44"


def test_a_dias_ice_has_no_visacion() -> None:
    dia = fsm.step(fsm.State.ICE_ISSUED, fsm.Event.VISA_ICE, fsm.Actor.OAECA, frozenset({"is_dia"}))

    assert isinstance(dia, fsm.Rejection)


def test_only_an_agency_visas_the_ice() -> None:
    titular = fsm.step(fsm.State.ICE_ISSUED, fsm.Event.VISA_ICE, fsm.Actor.TITULAR, EIA_FACTS)

    assert isinstance(titular, fsm.Rejection)
