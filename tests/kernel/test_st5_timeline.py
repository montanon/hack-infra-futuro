"""ST5 end to end through the kernel and the legal clock, against the public record (HIF-22).

What matches, and what does not:
- The evaluation clock. With the clock stopped from each ICSARA to its Adenda (ADR-0031), the días
  hábiles in which it runs, from admission to the record's "Plazo Evaluación" (2025-04-21), are 78:
  the record's "78 legales". Counted forward, the 23 that remain after the Adenda complementaria end
  on that very day. The ICE came 6 días hábiles before it, on 2025-04-10; the deadline had been
  extended on 2025-03-19 (Res. 202513001108).
- The PAC: unexplained. The record's "Fin Participación Ciudadana" is 2024-08-22, 32 días hábiles
  after the resolution that opened it (2024-07-05); Ley 19.300 art. 30 bis gives 20 días. The corpus
  dates no act 20 días before 08-22 ("DIA sent to PAC" on 07-30 gives 08-28), and lists observations
  up to 09-02 and the Informe final on 09-06, after that end. The start of ST5's PAC is not in the
  corpus (`scripts/seia_replay/seed.py` keeps it unknown too). The replay (HIF-128) counts from the
  opening resolution, which ends it on 2024-08-05; ST5's outcome does not change.
"""

import itertools
from datetime import date

from platform_api.services import seia_fsm_gen as fsm
from tests.kernel.st5_timeline import (
    DIAS_LEGALES,
    EVALUATION_DEADLINE,
    PAC_ENDED,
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


def test_the_evaluation_deadline_is_the_running_clock_counted_forward() -> None:
    adenda_complementaria = next(s.day for s in reversed(ST5) if s.event is fsm.Event.FILE_ADENDA)
    before = 30 + 25  # admission to the ICSARA, and the first Adenda to the ICSARA complementario
    assert fsm.add_dias_habiles(adenda_complementaria, DIAS_LEGALES - before) == EVALUATION_DEADLINE


def test_the_records_pac_end_is_not_20_dias_from_its_opening_resolution() -> None:
    opened = next(s.day for s in ST5 if s.event is fsm.Event.OPEN_PAC)
    assert fsm.add_dias_habiles(opened, 20) < PAC_ENDED  # the replay's count (HIF-128)
    assert fsm.dias_habiles_between(opened, PAC_ENDED) == 32  # unexplained: see the module docstring
