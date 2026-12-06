"""The SEIA kernel as generated from the Lean table (ADR-0018)."""

from pathlib import Path

from platform_api.services import seia_fsm_gen as fsm
from scripts.gen_fsm import lean_sources_hash

GENERATED = Path(fsm.__file__)


def test_the_sea_admits_a_filed_project() -> None:
    assert fsm.transition(fsm.State.FILED, fsm.Event.ADMIT, fsm.Actor.SEA) is fsm.State.ADMITTED


def test_the_proponent_cannot_admit_its_own_project_and_the_rejection_cites_the_law() -> None:
    result = fsm.transition(fsm.State.FILED, fsm.Event.ADMIT, fsm.Actor.TITULAR)

    assert isinstance(result, fsm.Rejection)
    assert result.legal_source == "RSEIA art. 31"
    assert "sea" in result.reason


def test_an_event_with_no_row_for_the_state_is_rejected() -> None:
    result = fsm.transition(fsm.State.ADMITTED, fsm.Event.ADMIT, fsm.Actor.SEA)

    assert isinstance(result, fsm.Rejection)
    assert "not allowed" in result.reason
    assert result.legal_source is None


def test_every_row_of_the_table_cites_its_legal_source() -> None:
    assert fsm.TABLE
    assert all(row.legal_source for row in fsm.TABLE)


def test_the_file_says_it_is_generated_from_lean_with_the_source_hash() -> None:
    header = GENERATED.read_text(encoding="utf-8").splitlines()[0]

    assert header.startswith("# GENERATED from formal/lean")
    assert f"sha256 {lean_sources_hash()}" in header
