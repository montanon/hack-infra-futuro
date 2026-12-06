"""The demo's Kimal simulation must keep working as the kernel grows (HIF-116 constraint)."""

import pytest
from sqlalchemy.orm import Session

from hif_db.models import Project, SeiaCase
from platform_api.services import cases
from platform_api.services import seia_fsm_gen as fsm
from scripts.seia_replay.seed import SIMULATIONS

A, E, S = fsm.Actor, fsm.Event, fsm.State


def test_the_kimal_demo_path_from_admitted_is_unchanged() -> None:
    facts = frozenset({"is_eia", "icsara_rounds_left", "pac_due", "pac_open"})
    state = S.ADMITTED
    for event, actor in [(E.ISSUE_ICSARA, A.SEA), (E.FILE_ADENDA, A.TITULAR), (E.CLOSE_PAC, A.SEA)]:
        result = fsm.step(state, event, actor, facts)
        assert isinstance(result, fsm.Transition), (state, event, result)
        state = result.target
    assert state is S.ADENDA_REVIEW


def _ice_guards_missing(session: Session, case: SeiaCase) -> list[tuple[str, ...]]:
    known = cases.guard_facts(cases.history(session, case.id), case.facts, on=cases.legal_day(None))  # as the router
    return [e.missing_guards for e in cases.enabled_events(S(case.state), A.SEA, known) if e.event is E.ISSUE_ICE]


@pytest.mark.parametrize("name", sorted(SIMULATIONS))
def test_after_the_evaluador_closes_the_pac_the_sea_may_issue_the_ice(session: Session, name: str) -> None:
    # HIF-168: the demo could never reach the ICE, because nothing recorded the PAC as closed.
    project = Project(key=f"seia:demo-168-{name}", name="Synthetic")
    session.add(project)
    session.flush()
    demo = SIMULATIONS[name]  # the demo's own state and facts, as the seed opens it
    case = cases.open_case(session, project_id=project.id, mode="simulation", state=demo.state, facts=demo.facts)
    for n, (event, actor) in enumerate([(E.ISSUE_ICSARA, A.SEA), (E.FILE_ADENDA, A.TITULAR)]):
        case = cases.apply_event(session, case.id, event, actor, idempotency_key=f"demo-{n}")
    assert _ice_guards_missing(session, case) == [("participation_closed",)]  # the PAC is still open

    case = cases.apply_event(session, case.id, E.CLOSE_PAC, A.SEA, idempotency_key="demo-close")
    assert _ice_guards_missing(session, case) == [()]
    assert cases.apply_event(session, case.id, E.ISSUE_ICE, A.SEA, idempotency_key="demo-ice").state == S.ICE_ISSUED


def test_every_demo_simulation_opens_with_its_pac_open() -> None:
    # The seed shows each simulation with an open PAC window: the ICE must wait for it to close.
    for name, demo in SIMULATIONS.items():
        assert "participation_closed" not in cases.guard_facts([], demo.facts, on=cases.legal_day(None)), name
