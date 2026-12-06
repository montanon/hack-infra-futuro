"""HIF-174: a recurso that is merely possible does not put a case in a party's inbox.

Invalidación and reposición (Ley 19.880 arts. 53, 59; `Seia.recursos`) stay open to the titular and to
citizens in almost every state from admission on. The inbox lists the cases waiting on a role, so it
leaves them out; the case's actions still offer them.
"""

from platform_api.services import cases, inbox
from platform_api.services import seia_fsm_gen as fsm

A, E, S = fsm.Actor, fsm.Event, fsm.State


def test_the_recursos_are_generated_from_lean() -> None:
    assert {E.REQUEST_INVALIDACION, E.FILE_REPOSICION, E.REJECT_REPOSICION} <= fsm.RECURSO_EVENTS


def test_a_citizen_is_not_waited_on_where_only_a_recurso_is_open() -> None:
    waiting = inbox.waiting_states(A.CITIZEN)
    # States where a recurso is open to citizens and nothing else waits on them, named by hand.
    for state in (S.ICE_ISSUED, S.AWAITING_PERMIT, S.DELAY_DENOUNCED, S.RCA_FIRM_FAVOURABLE):
        assert state not in waiting, state


def test_the_titular_is_still_waited_on_where_it_must_answer() -> None:
    assert S.AWAITING_ADENDA in inbox.waiting_states(A.TITULAR)  # the Adenda is the titular's


def test_the_early_terminations_reposicion_still_waits_on_the_titular() -> None:
    assert S.EARLY_TERMINATED in inbox.waiting_states(A.TITULAR)


def test_the_actions_still_offer_a_recurso() -> None:
    offered = {e.event for e in cases.enabled_events(S.ICE_ISSUED, A.TITULAR)}
    assert E.REQUEST_INVALIDACION in offered


def test_the_pre_reform_tribunal_claim_needs_an_rca() -> None:
    claim = {r.source for r in fsm.TABLE if r.event is E.SUE_ON_INVALIDACION}
    assert S.RCA_FAVOURABLE in claim
    assert S.EXECUTING in claim
    assert not claim & {S.ADMITTED, S.ADENDA_REVIEW, S.ICE_ISSUED}


def test_a_citizen_is_waited_on_where_a_claim_of_their_own_is_open() -> None:
    waiting = inbox.waiting_states(A.CITIZEN)
    assert S.RCA_FAVOURABLE in waiting  # the reclamación
    assert S.EXECUTING in waiting  # the revisión
