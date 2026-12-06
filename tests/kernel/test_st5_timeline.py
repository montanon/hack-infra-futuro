"""ST5 end to end through the kernel and the legal clock, against the public record (HIF-22).

Differences between the clock and the record, each with its reason:
- The PAC: the record's PAC ended on 2024-08-22, 20 días hábiles after 2024-07-24, not after the
  resolution that opened it (2024-07-05, which gives 2024-08-05). The 20 días of Ley 19.300
  art. 30 bis count from a later act, likely the PAC notice; the corpus does not say from which
  (`participation.md`). The replay counts from the opening resolution (HIF-128), which ends ST5's
  PAC 12 días hábiles early. That does not change ST5's outcome.
- The evaluation clock matches exactly: with the clock stopped from each ICSARA to its Adenda
  (ADR-0031), admission to the "Plazo Evaluación" runs 78 días hábiles, the record's figure.
"""

import itertools
from datetime import date, timedelta

from platform_api.services import seia_fsm_gen as fsm
from tests.kernel.st5_timeline import (
    DAYS_ELAPSED,
    DIAS_LEGALES,
    EVALUATION_DEADLINE,
    PAC_ENDED,
    PRESENTED,
    ST5,
)


def test_every_st5_step_is_accepted_and_ends_in_a_favourable_rca() -> None:
    state = fsm.State.TO_BE_FILED
    for s in ST5:
        result = fsm.step(state, s.event, s.actor, s.facts)
        assert isinstance(result, fsm.Transition), (s.day, s.event, result)
        state = result.target
    assert state is fsm.State.RCA_FAVOURABLE


def test_the_steps_are_in_date_order_and_each_cites_the_corpus() -> None:
    assert [s.day for s in ST5] == sorted(s.day for s in ST5)
    assert all(s.source.startswith("corpus seia/") for s in ST5)


def test_the_running_clock_stops_during_each_adenda_and_matches_the_records_78_dias() -> None:
    """Sum the días hábiles between consecutive steps while the case sits in an evaluation state
    whose clock runs; the stretch that ends with the ICE counts to the record's deadline instead."""
    state = fsm.State.TO_BE_FILED
    entered: list[tuple[fsm.State, date]] = []
    for s in ST5:
        result = fsm.step(state, s.event, s.actor, s.facts)
        assert isinstance(result, fsm.Transition)
        state = result.target
        entered.append((state, s.day))
    running = 0
    for (held, since), (after, until) in itertools.pairwise(entered):
        if held in (fsm.State.FILED, fsm.State.ICE_ISSUED) or held in fsm.CLOCK_STOPPED:
            continue
        end = EVALUATION_DEADLINE if after is fsm.State.ICE_ISSUED else until
        running += fsm.dias_habiles_between(since, end)
    assert running == DIAS_LEGALES
    assert timedelta(days=DAYS_ELAPSED) == (EVALUATION_DEADLINE - PRESENTED)


def test_the_records_pac_ran_20_dias_from_a_later_act_than_its_opening_resolution() -> None:
    opened = next(s.day for s in ST5 if s.event is fsm.Event.OPEN_PAC)
    from_opening = fsm.add_dias_habiles(opened, 20)
    assert from_opening < PAC_ENDED  # the replay's count (HIF-128) ends early
    assert fsm.dias_habiles_between(from_opening, PAC_ENDED) == 12  # the difference, listed above
    assert fsm.add_dias_habiles(PAC_ENDED - timedelta(days=29), 20) == PAC_ENDED  # from 2024-07-24
