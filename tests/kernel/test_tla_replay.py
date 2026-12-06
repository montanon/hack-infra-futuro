"""Every committed TLC behaviour of specs/seia_procedure replays through the generated kernel (HIF-21).

The spec checks interleavings; the kernel checks single steps. Replaying the spec's behaviours
step by step through `seia_fsm_gen.step` proves both agree on every step the spec takes.
"""

import dataclasses

import pytest

from platform_api.services import seia_fsm_gen as fsm
from scripts.tla_replay.behaviours import BUGGY, GOOD, Behaviour, load
from scripts.tla_replay.mapping import EVENTS
from scripts.tla_replay.replay import FACTS_READ, Accepted, Disagreement, guard_facts, replay

GOOD_BEHAVIOURS = load(GOOD).behaviours
KERNEL_GUARDS = {guard for row in fsm.TABLE for guard in row.guards}


@pytest.mark.parametrize("behaviour", GOOD_BEHAVIOURS, ids=[b.name for b in GOOD_BEHAVIOURS])
def test_the_kernel_accepts_every_step_of_the_behaviour_and_reaches_the_spec_state(behaviour: Behaviour) -> None:
    result = replay(behaviour)

    if isinstance(result, Disagreement):
        pytest.fail(str(result))
    kernel_steps = [s for s in behaviour.steps[1:] if s.kernel]
    assert len(result.rows) == len(kernel_steps)
    if kernel_steps:
        assert result.rows[-1].target.value == kernel_steps[-1].state


def test_the_replay_starts_in_filed_and_skips_only_the_spec_level_steps() -> None:
    results = [(b, replay(b)) for b in GOOD_BEHAVIOURS]
    accepted = [(b, r) for b, r in results if isinstance(r, Accepted)]

    assert all(b.steps[0].state == "filed" for b, _ in accepted)
    skipped = {b.steps[i].event for b, r in accepted for i in r.skipped}
    assert skipped == {"report_deadline_lapses", "deem_report"}


def test_the_behaviours_cover_every_kernel_event_the_spec_takes() -> None:
    taken = {s.event for b in GOOD_BEHAVIOURS for s in b.steps if s.kernel}

    assert set(EVENTS) - taken == set()


def test_every_fact_the_replay_derives_is_one_a_kernel_guard_reads() -> None:
    assert FACTS_READ <= KERNEL_GUARDS


def test_participation_is_closed_only_when_no_pac_or_pcpi_is_due_or_open() -> None:
    behaviour = next(b for b in GOOD_BEHAVIOURS if b.steps[0].spec.is_eia and b.steps[0].spec.pac == "due")
    filed, admitted = behaviour.steps[0], behaviour.steps[1]
    closed = dataclasses.replace(filed, spec=dataclasses.replace(filed.spec, pac="closed", pcpi="na"))

    assert "participation_closed" not in guard_facts(filed, admitted)
    assert "participation_closed" in guard_facts(closed, admitted)
    assert {"is_eia", "pac_due"} <= guard_facts(filed, admitted)


def test_a_step_by_the_wrong_actor_is_rejected_with_the_kernels_reason() -> None:
    behaviour = next(b for b in GOOD_BEHAVIOURS if len(b.steps) > 2 and b.steps[1].event == "admit")
    steps = list(behaviour.steps)
    steps[1] = dataclasses.replace(steps[1], actor="titular")
    mutant = dataclasses.replace(behaviour, name=behaviour.name + "-wrong-actor", steps=tuple(steps))
    expected = fsm.step(fsm.State.FILED, fsm.Event.ADMIT, fsm.Actor.TITULAR)
    assert isinstance(expected, fsm.Rejection)

    result = replay(mutant)

    assert result == Disagreement(
        behaviour=mutant.name, index=1, event="admit", actor="titular", state="filed", reason=expected.reason
    )
    assert str(result).startswith(f"{mutant.name} step 1: titular admit in filed: ")


def test_a_case_fact_the_spec_state_denies_is_rejected_with_the_kernels_reason() -> None:
    behaviour = next(b for b in GOOD_BEHAVIOURS if any(s.event == "issue_ice" for s in b.steps))
    index = next(i for i, s in enumerate(behaviour.steps) if s.event == "issue_ice")
    steps = list(behaviour.steps)
    before = steps[index - 1]
    steps[index - 1] = dataclasses.replace(before, spec=dataclasses.replace(before.spec, pac="open"))
    mutant = dataclasses.replace(behaviour, name=behaviour.name + "-pac-open", steps=tuple(steps))

    result = replay(mutant)

    assert isinstance(result, Disagreement)
    assert (result.index, result.event) == (index, "issue_ice")
    assert result.reason == f"issue_ice in state {before.state} requires: participation_closed"


def test_a_behaviour_whose_filing_contradicts_its_kind_is_refused() -> None:
    behaviour = next(b for b in GOOD_BEHAVIOURS if b.steps[0].event == "file_eia")
    steps = (dataclasses.replace(behaviour.steps[0], event="file_dia"), *behaviour.steps[1:])

    with pytest.raises(ValueError, match="starts with a filing"):
        replay(dataclasses.replace(behaviour, steps=steps))


def test_the_kernel_accepts_the_buggy_behaviour_up_to_its_ice() -> None:
    (behaviour,) = load(BUGGY).behaviours

    result = replay(dataclasses.replace(behaviour, steps=behaviour.steps[:-1]))

    assert isinstance(result, Accepted)


def test_the_buggy_behaviour_issues_the_ice_on_a_report_past_its_deadline() -> None:
    (behaviour,) = load(BUGGY).behaviours
    before, last = behaviour.steps[-2], behaviour.steps[-1]

    assert last.state == "ice_issued"
    assert last.spec.ice
    assert not before.spec.ice
    assert "overdue" in last.spec.reports.values()
    assert "report_deadline_lapses" in {s.event for s in behaviour.steps}


@pytest.mark.xfail(strict=True, raises=AssertionError, reason="HIF-101: the kernel has no deemed-report rule")
def test_the_kernel_rejects_the_ice_of_the_buggy_behaviour() -> None:
    (behaviour,) = load(BUGGY).behaviours
    last = len(behaviour.steps) - 1

    result = replay(behaviour)

    assert isinstance(result, Disagreement), "the kernel accepted an ICE issued on a report past its deadline"
    assert (result.index, result.event) == (last, behaviour.steps[last].event)
