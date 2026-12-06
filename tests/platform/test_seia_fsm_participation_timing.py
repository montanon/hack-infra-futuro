"""Participation that opens after the first ICSARA, and a DIA's PAC ending by its plazo (HIF-118).

Corpus `seia/participation.md` (official): a DIA's PAC is not tied to admission and often runs
after the first ICSARA (RSEIA art. 53); it lasts 20 días (Ley 19.300 art. 30 bis) and ends with
them, not by an act. The PCPI has no start fixed by the norms; in SEA practice it runs alongside
the ICSARA rounds and must end before the ICE.
"""

import pytest

from platform_api.services import seia_fsm_gen as fsm

A, E, S = fsm.Actor, fsm.Event, fsm.State
DIA = frozenset({"is_dia", "pac_due", "pac_unopened"})
EIA = frozenset({"is_eia", "indigenous_directly_affected"})
AFTER_ICSARA = [S.AWAITING_ADENDA, S.ADENDA_REVIEW]


def stays(state: fsm.State, event: fsm.Event, actor: fsm.Actor, facts: frozenset[str]) -> fsm.Transition:
    result = fsm.step(state, event, actor, facts)
    assert isinstance(result, fsm.Transition), (state, event, result)
    assert result.target is state
    return result


@pytest.mark.parametrize("state", AFTER_ICSARA)
def test_citizens_request_and_the_sea_opens_a_dias_pac_after_the_first_icsara(state: fsm.State) -> None:
    assert "RSEIA" in stays(state, E.REQUEST_PAC, A.CITIZEN, DIA).legal_source
    assert "53" in stays(state, E.OPEN_PAC, A.SEA, DIA).legal_source


@pytest.mark.parametrize("state", AFTER_ICSARA)
def test_the_sea_opens_a_pcpi_alongside_the_icsara_rounds_as_an_inferred_rule(state: fsm.State) -> None:
    assert stays(state, E.OPEN_PCPI, A.SEA, EIA).inferred


@pytest.mark.parametrize("state", [S.ADMITTED, *AFTER_ICSARA])
def test_a_dias_pac_ends_by_the_clock_when_its_20_dias_run_out(state: fsm.State) -> None:
    row = stays(state, E.PAC_PERIOD_ENDS, A.CLOCK, DIA | {"pac_period_lapsed"})
    assert "30 bis" in row.legal_source


def test_the_clock_ends_a_pac_only_once_its_period_has_lapsed_and_only_a_dias() -> None:
    assert isinstance(fsm.step(S.ADMITTED, E.PAC_PERIOD_ENDS, A.SEA, DIA | {"pac_period_lapsed"}), fsm.Rejection)
    assert isinstance(fsm.step(S.ADMITTED, E.PAC_PERIOD_ENDS, A.CLOCK, DIA), fsm.Rejection)
    eia = frozenset({"is_eia", "pac_due", "pac_period_lapsed"})
    assert isinstance(fsm.step(S.ADMITTED, E.PAC_PERIOD_ENDS, A.CLOCK, eia), fsm.Rejection)


def test_participation_does_not_open_once_the_ice_is_issued() -> None:
    assert isinstance(fsm.step(S.ICE_ISSUED, E.OPEN_PAC, A.SEA, DIA), fsm.Rejection)
    assert isinstance(fsm.step(S.ICE_ISSUED, E.OPEN_PCPI, A.SEA, EIA), fsm.Rejection)
