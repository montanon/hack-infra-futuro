"""HIF-168: closing participation records it, so the ICE can follow (Ley 19.300 arts. 29, 30 bis).

A row may set or clear case facts. Closing the PAC, the PCPI or a new round sets
`participation_closed`; opening any of them clears it. The case service stores the result.
"""

import pytest

from platform_api.services import seia_fsm_gen as fsm

A, E, S = fsm.Actor, fsm.Event, fsm.State
EIA = frozenset({"is_eia", "pac_due", "indigenous_directly_affected"})


def row(state: fsm.State, event: fsm.Event, actor: fsm.Actor, facts: frozenset[str]) -> fsm.Transition:
    result = fsm.step(state, event, actor, facts)
    assert isinstance(result, fsm.Transition), result
    return result


@pytest.mark.parametrize("state", [S.ADMITTED, S.AWAITING_ADENDA, S.ADENDA_REVIEW])
def test_closing_the_pac_records_that_participation_is_closed(state: fsm.State) -> None:
    closed = row(state, E.CLOSE_PAC, A.SEA, EIA)

    assert "participation_closed" in closed.sets
    assert "participation_closed" in fsm.facts_after(closed, EIA)


def test_opening_participation_again_clears_it() -> None:
    facts = EIA | {"participation_closed"}

    assert "participation_closed" not in fsm.facts_after(row(S.ADMITTED, E.OPEN_PAC, A.SEA, facts), facts)
    assert "participation_closed" not in fsm.facts_after(row(S.ADMITTED, E.OPEN_PCPI, A.SEA, facts), facts)
    new_round = row(
        S.ADENDA_REVIEW, E.OPEN_NEW_PARTICIPATION_ROUND, A.SEA, facts | {"adenda_substantive", "new_round_due"}
    )
    assert "participation_closed" not in fsm.facts_after(new_round, facts)


def test_a_step_that_says_nothing_about_a_fact_keeps_it() -> None:
    facts = EIA | {"participation_closed", "icsara_rounds_left"}

    assert fsm.facts_after(row(S.ADMITTED, E.ISSUE_ICSARA, A.SEA, facts), facts) == facts
