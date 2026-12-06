"""The kernel's row-shaped step and its version hash, for the case history (HIF-74)."""

from pathlib import Path

from platform_api.services import seia_fsm_gen as fsm
from scripts.gen_fsm import lean_sources_hash

A, E, S = fsm.Actor, fsm.Event, fsm.State


def test_a_legal_step_returns_its_row_with_the_legal_source() -> None:
    row = fsm.step(S.FILED, E.ADMIT, A.SEA)

    assert isinstance(row, fsm.Transition)
    assert (row.source, row.event, row.actor, row.target) == (S.FILED, E.ADMIT, A.SEA, S.ADMITTED)
    assert row.legal_source == "RSEIA art. 31"
    assert row.inferred is False


def test_step_and_transition_agree_on_every_outcome() -> None:
    cases = [
        (S.FILED, E.ADMIT, A.TITULAR, frozenset()),
        (S.TO_BE_FILED, E.FILE_DIA, A.TITULAR, frozenset()),
        (S.ADMITTED, E.ADMIT, A.SEA, frozenset()),
        (S.TO_BE_FILED, E.FILE_DIA, A.TITULAR, frozenset({"no_art_11_effect"})),
    ]
    for state, event, actor, facts in cases:
        row = fsm.step(state, event, actor, facts)
        result = fsm.transition(state, event, actor, facts)
        if isinstance(row, fsm.Rejection):
            assert result == row
        else:
            assert result is row.target


def test_the_kernel_names_the_hash_of_the_lean_sources_it_came_from() -> None:
    assert lean_sources_hash() == fsm.KERNEL_SHA256
    header = Path(fsm.__file__).read_text(encoding="utf-8").splitlines()[0]
    assert fsm.KERNEL_SHA256 in header


def test_a_wrong_actor_is_rejected_with_the_rule_that_names_the_right_one() -> None:
    row = fsm.step(S.FILED, E.ADMIT, A.TITULAR)

    assert isinstance(row, fsm.Rejection)
    assert row.legal_source == "RSEIA art. 31"
    assert "only sea" in row.reason
    assert fsm.transition(S.FILED, E.ADMIT, A.TITULAR) == row


def test_a_missing_guard_is_rejected_naming_the_guard() -> None:
    row = fsm.step(S.TO_BE_FILED, E.FILE_DIA, A.TITULAR)

    assert isinstance(row, fsm.Rejection)
    assert "no_art_11_effect" in row.reason
    assert row.legal_source is not None


def test_an_event_with_no_rule_in_the_state_has_no_legal_source() -> None:
    row = fsm.step(S.ADMITTED, E.ADMIT, A.SEA)

    assert isinstance(row, fsm.Rejection)
    assert row.legal_source is None
