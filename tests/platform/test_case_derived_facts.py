"""HIF-162: the case service derives the case's kind and the law in force; no caller asserts them.

`is_dia` / `is_eia` come from the case's filing step (`file_dia` / `file_eia`) or, for a case that
started past filing (an import, a demo), from the facts stored when it was opened (`Seia/Phase1_2.lean`).
The regime fact comes from the step's legal date: the law in force that day (ADR-0033).
"""

from datetime import UTC, date, datetime

import pytest
from sqlalchemy.orm import Session

from hif_db.models import CaseEvent, Expediente, Project, SeiaCase
from platform_api.services import cases
from platform_api.services import seia_fsm_gen as fsm

A, E, S = fsm.Actor, fsm.Event, fsm.State
BEFORE = date(2026, 10, 1)
FROM = date(2026, 11, 2)


def log(*events: str) -> list[CaseEvent]:
    return [
        CaseEvent(seq=n, kind="step", event=e, from_state="filed", kernel_sha256="k", idempotency_key=f"k{n}")
        for n, e in enumerate(events, start=1)
    ]


def open_at(session: Session, state: fsm.State, facts: frozenset[str]) -> SeiaCase:
    project = Project(key="seia:162", name="Synthetic")
    session.add(project)
    session.flush()
    expediente = Expediente(project_id=project.id, seia_id=162, name="Synthetic")
    session.add(expediente)
    session.flush()
    return cases.open_case(session, expediente_id=expediente.id, mode="live", state=state, facts=facts)


def test_the_kind_comes_from_the_filing_step_over_any_stored_or_given_fact() -> None:
    assert "is_eia" in cases.guard_facts(log("file_eia"), frozenset(), on=BEFORE)
    dia = cases.guard_facts(log("file_dia"), frozenset({"is_eia"}), on=BEFORE)
    assert "is_dia" in dia
    assert "is_eia" not in dia


def test_a_case_refiled_as_the_other_instrument_takes_the_latest_kind() -> None:
    refiled = cases.guard_facts(log("file_dia", "file_anew", "file_eia"), frozenset(), on=BEFORE)
    assert "is_eia" in refiled
    assert "is_dia" not in refiled


def test_a_naive_legal_time_is_refused() -> None:
    with pytest.raises(ValueError, match="timezone"):
        cases.legal_day(datetime(2026, 11, 2, 12))  # noqa: DTZ001 -- the naive time under test


def test_without_a_filing_step_the_stored_kind_holds() -> None:
    assert "is_eia" in cases.guard_facts([], frozenset({"is_eia"}), on=BEFORE)


def test_the_regime_is_the_law_in_force_on_the_steps_day() -> None:
    assert "law_before_21850" in cases.guard_facts([], frozenset({"law_from_21850"}), on=BEFORE)
    after = cases.guard_facts([], frozenset({"law_before_21850"}), on=FROM)
    assert "law_from_21850" in after
    assert "law_before_21850" not in after


def test_visa_ice_on_an_eia_case_needs_no_is_eia_from_the_caller(session: Session) -> None:
    case = open_at(session, S.ICE_ISSUED, frozenset({"is_eia"}))
    cases.apply_event(session, case.id, E.VISA_ICE, A.OAECA, idempotency_key="v1")
    assert cases.get_case(session, case.id).state == S.ICE_ISSUED.value
    assert cases.history(session, case.id)[-1].event == E.VISA_ICE.value


def test_a_caller_cannot_make_a_dia_an_eia(session: Session) -> None:
    case = open_at(session, S.ICE_ISSUED, frozenset({"is_dia"}))
    with pytest.raises(cases.StepRejectedError):
        cases.apply_event(session, case.id, E.VISA_ICE, A.OAECA, idempotency_key="v1", facts={"is_eia"})


DEEMED = frozenset({"decision_period_lapsed", "decision_requested"})


def test_a_reclamacion_is_deemed_rejected_from_ley_21850_on(session: Session) -> None:
    case = open_at(session, S.RECLAMACION_ON_FAVOURABLE, frozenset({"is_eia"}))
    cases.apply_event(
        session,
        case.id,
        E.DEEMED_REJECTION,
        A.CLOCK,
        idempotency_key="d1",
        facts=DEEMED,
        system=True,
        occurred_at=datetime(2026, 11, 2, 12, tzinfo=UTC),
    )
    assert cases.get_case(session, case.id).state == S.DECIDED_ON_FAVOURABLE.value


def test_before_ley_21850_no_caller_fact_makes_it_deemed_rejected(session: Session) -> None:
    case = open_at(session, S.RECLAMACION_ON_FAVOURABLE, frozenset({"is_eia"}))
    with pytest.raises(cases.StepRejectedError):
        cases.apply_event(
            session,
            case.id,
            E.DEEMED_REJECTION,
            A.CLOCK,
            idempotency_key="d1",
            facts=DEEMED | {"law_from_21850"},
            system=True,
            occurred_at=datetime(2026, 10, 1, 12, tzinfo=UTC),
        )
