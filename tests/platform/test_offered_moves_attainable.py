"""A case view offers only moves that can succeed (pre-demo bug).

``GET /cases/{id}?actor=`` offered moves whose missing guard no one can ever make true on the case: the
other instrument's kind fact (``publish_dia_list`` on an EIA), or a fact the server neither derives nor
stores (``actor_has_standing``, ``indigenous_land_nearby``). A request
never carries facts, so clicking them could only be refused. A move whose missing guard the case's own
history can still make true stays offered with what it lacks: the ICE before participation closes. So
does one whose missing fact the actor itself states with it (ADR-0037): the SEA's finding of indigenous
land nearby with its meetings, the titular's sworn DIA. So does one missing only what the caller's own record
gives (HIF-214): the citizen's reclamación, from an observation in the PAC.
"""

from platform_api.services import case_facts, case_periods, cases, standing
from platform_api.services import seia_fsm_gen as fsm

E, A, S = fsm.Event, fsm.Actor, fsm.State
EIA, DIA = frozenset({"is_eia"}), frozenset({"is_dia"})

# What the server can make true on a case later: the facts it derives from the history and the date.
SERVER_DERIVED = (
    case_facts.DERIVED_FACTS
    | {
        "pac_period_lapsed",
        "reclamacion_period_lapsed",
        "within_reclamacion_period",
        "court_period_lapsed",
        "new_round_due",
    }
    | case_periods.APPEAL_FACTS
)


def offered(state: fsm.State, actor: fsm.Actor, facts: frozenset[str]) -> dict[fsm.Event, tuple[str, ...]]:
    known = cases.guard_facts([], facts, on=cases.legal_day(None))
    return {e.event: e.missing_guards for e in cases.offered_events(state, actor, known)}


def test_the_kimal_evaluador_is_not_offered_moves_that_can_only_be_refused() -> None:
    moves = offered(S.ADMITTED, A.SEA, EIA)
    assert not {E.PUBLISH_DIA_LIST, E.TERMINATE_EARLY} & moves.keys()
    # The SEA states its own finding with the meetings, so they are offered, asking for it.
    assert moves[E.HOLD_INDIGENOUS_MEETINGS] == ("indigenous_land_nearby",)


def test_the_ice_stays_offered_with_participation_closed_missing() -> None:
    moves = offered(S.ADMITTED, A.SEA, EIA)
    assert moves[E.ISSUE_ICE] == ("participation_closed",)
    assert moves[E.ISSUE_ICSARA] == ()
    assert moves[E.CLOSE_PAC] == ()


def test_the_kimal_vecino_is_not_offered_moves_that_can_only_be_refused() -> None:
    moves = offered(S.ADMITTED, A.CITIZEN, EIA)
    assert not {E.REQUEST_PAC, E.FILE_REPOSICION, E.REQUEST_INVALIDACION} & moves.keys()


def test_the_kimal_titular_is_offered_the_recursos_the_dates_decide() -> None:
    """The titular's recursos need only their period, which the act's date gives (HIF-215)."""
    moves = offered(S.ADMITTED, A.TITULAR, EIA)
    assert moves[E.FILE_REPOSICION] == ("within_reposicion_period",)
    assert moves[E.REQUEST_INVALIDACION] == ("within_invalidacion_period",)
    assert moves[E.PUBLISH_EXTRACT] == ()


def test_a_dia_is_offered_its_own_instruments_moves() -> None:
    assert offered(S.ADMITTED, A.SEA, DIA)[E.PUBLISH_DIA_LIST] == ()
    assert offered(S.ADMITTED, A.CITIZEN, DIA)[E.REQUEST_PAC] == ()
    assert E.PUBLISH_EXTRACT not in offered(S.ADMITTED, A.TITULAR, DIA)


def test_a_stored_fact_makes_its_move_offered() -> None:
    # A demo or import that records the fact on the case: the move can succeed, so it is offered.
    assert offered(S.ADMITTED, A.SEA, EIA | {"indigenous_land_nearby"})[E.HOLD_INDIGENOUS_MEETINGS] == ()


def test_every_offered_move_lacks_only_what_the_server_can_derive() -> None:
    for facts in (EIA, DIA):
        for state in fsm.State:
            for actor in fsm.Actor:
                for event, missing in offered(state, actor, facts).items():
                    statable = case_facts.declarable(event, actor, []) | standing.attainable_for(event)
                    assert set(missing) <= SERVER_DERIVED | statable, (state, actor, event, missing)
