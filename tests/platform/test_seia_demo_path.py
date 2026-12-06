"""The demo's Kimal simulation must keep working as the kernel grows (HIF-116 constraint)."""

from platform_api.services import seia_fsm_gen as fsm

A, E, S = fsm.Actor, fsm.Event, fsm.State


def test_the_kimal_demo_path_from_admitted_is_unchanged() -> None:
    facts = frozenset({"is_eia", "icsara_rounds_left", "pac_due"})
    state = S.ADMITTED
    for event, actor in [(E.ISSUE_ICSARA, A.SEA), (E.FILE_ADENDA, A.TITULAR), (E.CLOSE_PAC, A.SEA)]:
        result = fsm.step(state, event, actor, facts)
        assert isinstance(result, fsm.Transition), (state, event, result)
        state = result.target
    assert state is S.ADENDA_REVIEW
