"""Phase 5 of the generated SEIA kernel: execution, caducidad, revisión and SMA sanctions (HIF-17)."""

from platform_api.services import seia_fsm_gen as fsm

A, E, S = fsm.Actor, fsm.Event, fsm.State


def test_caducidad_needs_the_sma_to_verify_before_the_sea_declares() -> None:
    lapsed = frozenset({"five_anos_without_execution"})

    declared = fsm.transition(S.LAPSE_VERIFIED, E.DECLARE_LAPSE, A.SEA)
    assert declared is S.RCA_LAPSED
    assert isinstance(fsm.transition(S.RCA_FIRM_FAVOURABLE, E.DECLARE_LAPSE, A.SEA), fsm.Rejection)
    verified = fsm.transition(S.RCA_FIRM_FAVOURABLE, E.REQUIRE_LAPSE_DECLARATION, A.SMA, lapsed)
    assert verified is S.LAPSE_VERIFIED
    assert S.RCA_LAPSED in fsm.TERMINAL


def test_a_project_in_execution_does_not_lapse_for_time() -> None:
    started = fsm.transition(
        S.DEEMED_APPROVED, E.REPORT_EXECUTION_START, A.TITULAR, frozenset({"within_5_anos_of_notification"})
    )
    assert started is S.EXECUTING

    result = fsm.transition(started, E.REQUIRE_LAPSE_DECLARATION, A.SMA, frozenset({"five_anos_without_execution"}))
    assert isinstance(result, fsm.Rejection)
    assert "grave_repeated_infringements" in result.reason


def test_revision_only_while_executing() -> None:
    grounds = frozenset({"revision_grounds"})

    before = fsm.transition(S.RCA_FIRM_FAVOURABLE, E.REQUEST_REVISION, A.SMA, grounds)
    assert isinstance(before, fsm.Rejection)
    under = fsm.transition(S.EXECUTING, E.REQUEST_REVISION, A.SMA, grounds)
    assert under is S.REVISION_UNDERWAY
    neighbour = fsm.transition(S.EXECUTING, E.REQUEST_REVISION, A.CITIZEN, grounds)
    assert isinstance(neighbour, fsm.Rejection)
    assert "actor_directly_affected" in neighbour.reason
    done = fsm.transition(under, E.DECIDE_REVISION, A.SEA, frozenset({"revision_hearing_held"}))
    assert done is S.EXECUTING


def test_a_sanction_from_charges_to_the_tribunal() -> None:
    charges = frozenset({"infringement_found", "within_3_anos_of_offence"})

    procedure = fsm.transition(S.EXECUTING, E.FORMULATE_CHARGES, A.SMA, charges)
    assert procedure is S.SANCTION_PROCEDURE
    fined = fsm.transition(procedure, E.IMPOSE_WARNING_OR_FINE, A.SMA)
    assert fined is S.SANCTION_IMPOSED
    claimed = fsm.transition(fined, E.CLAIM_AGAINST_SMA, A.TITULAR, frozenset({"within_15_dias_habiles_of_sanction"}))
    assert claimed is S.SANCTION_CHALLENGED
    row = fsm.step(claimed, E.TRIBUNAL_UPHOLDS_SANCTION, A.COURT)
    assert isinstance(row, fsm.Transition)
    assert row.target is S.EXECUTING
    assert row.legal_source == "LOSMA art. 56"


def test_revocation_needs_a_grave_infringement_and_the_tribunals_consulta() -> None:
    leve = fsm.transition(S.SANCTION_PROCEDURE, E.REVOKE_RCA, A.SMA)
    assert isinstance(leve, fsm.Rejection)
    assert "class_grave_or_gravisima" in leve.reason

    consulta = fsm.transition(S.SANCTION_PROCEDURE, E.REVOKE_RCA, A.SMA, frozenset({"class_grave_or_gravisima"}))
    assert consulta is S.REVOCATION_IN_CONSULTA
    assert isinstance(fsm.transition(consulta, E.CONSULTA_APPROVES, A.SMA), fsm.Rejection)
    assert fsm.transition(consulta, E.CONSULTA_APPROVES, A.COURT) is S.RCA_REVOKED


def test_a_met_compliance_programme_ends_the_procedure() -> None:
    filed = fsm.transition(
        S.SANCTION_PROCEDURE,
        E.FILE_COMPLIANCE_PROGRAMME,
        A.TITULAR,
        frozenset({"within_10_dias_of_charges", "programme_not_barred"}),
    )
    assert filed is S.PROGRAMME_FILED
    running = fsm.transition(filed, E.APPROVE_COMPLIANCE_PROGRAMME, A.SMA)
    assert isinstance(running, fsm.State)
    assert running is S.PROGRAMME_RUNNING
    assert fsm.transition(running, E.DECLARE_PROGRAMME_MET, A.SMA) is S.EXECUTING
    assert fsm.transition(running, E.DECLARE_PROGRAMME_BREACHED, A.SMA) is S.SANCTION_PROCEDURE


def test_the_payment_discount_applies_to_a_fine_only() -> None:
    in_time = frozenset({"within_5_dias_habiles_of_sanction"})

    closure = fsm.transition(S.SANCTION_IMPOSED, E.PAY_FINE_WITH_DISCOUNT, A.TITULAR, in_time)
    assert isinstance(closure, fsm.Rejection)
    assert "sanction_is_fine" in closure.reason
    paid = fsm.transition(S.SANCTION_IMPOSED, E.PAY_FINE_WITH_DISCOUNT, A.TITULAR, in_time | {"sanction_is_fine"})
    assert paid is S.EXECUTING
