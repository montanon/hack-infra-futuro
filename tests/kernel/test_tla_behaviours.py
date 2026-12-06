"""The committed TLC behaviours of specs/seia_procedure, and the spec-to-kernel name mapping (HIF-21).

The behaviours are regenerated with Docker (`make tla-behaviours`); these tests need neither.
"""

from pathlib import Path

import pytest

from scripts.tla_replay import mapping
from scripts.tla_replay.behaviours import BUGGY, GOOD, SPEC_DIR, load, spec_sha256
from scripts.tla_replay.simulate import parse_states, to_steps

SPEC = SPEC_DIR / "SeiaProcedure.tla"


@pytest.mark.parametrize("path", [GOOD, BUGGY], ids=["good", "buggy"])
def test_the_behaviours_were_generated_from_the_current_spec(path: Path) -> None:
    header = load(path).header

    assert header.spec_sha256 == spec_sha256(), (
        f"{path.name} is stale: specs/seia_procedure changed. Regenerate with `make tla-behaviours`."
    )


def test_a_changed_spec_file_changes_the_spec_hash(tmp_path: Path) -> None:
    for source in SPEC_DIR.iterdir():
        (tmp_path / source.name).write_bytes(source.read_bytes())
    before = spec_sha256(tmp_path)

    (tmp_path / "SeiaProcedure.cfg").write_text("CONSTANTS MaxRemands = 2\n", encoding="utf-8")

    assert before == spec_sha256()
    assert spec_sha256(tmp_path) != before


def test_the_good_behaviours_record_their_seed_and_are_not_trivial() -> None:
    good = load(GOOD)

    assert good.header.config == "SeiaProcedure.cfg"
    assert good.header.seed > 0
    assert len(good.behaviours) >= 50
    assert max(len(b.steps) for b in good.behaviours) >= 10


def test_every_name_the_spec_defines_has_a_kernel_mapping_or_a_stated_skip() -> None:
    names = mapping.spec_names(SPEC.read_text(encoding="utf-8"))

    assert {"filed", "rca_firm_favourable", "cassation_on_annulment_unfavourable", "deem_report"} <= names
    assert mapping.unmapped(names) == set()


def test_a_name_added_to_the_spec_without_a_mapping_is_reported() -> None:
    text = SPEC.read_text(encoding="utf-8") + '\nNew == Step("hold_a_hearing", "judge")\n'

    assert mapping.unmapped(mapping.spec_names(text)) == {"hold_a_hearing", "judge"}


def test_every_name_seen_in_the_behaviours_is_mapped() -> None:
    seen = {
        name
        for path in (GOOD, BUGGY)
        for behaviour in load(path).behaviours
        for step in behaviour.steps
        for name in (step.event, step.actor, step.state)
    }

    assert mapping.unmapped(seen) == set()


def test_the_spec_level_steps_are_skipped_because_of_hif_101() -> None:
    assert set(mapping.SKIPPED_EVENTS) == {"report_deadline_lapses", "deem_report"}
    assert all("HIF-101" in reason for reason in mapping.SKIPPED_EVENTS.values())


TRACE_FILE = """\
---------------- MODULE trace_0_0 -----------------
STATE_1 ==
/\\ st = "filed"
/\\ last = [event |-> "file_dia", actor |-> "titular", kernel |-> TRUE]
/\\ reports = (a1 :> "pending" @@ a2 :> "pending")
/\\ remands = 0


STATE_2 ==
/\\ st = "admitted"
/\\ last = [ event |-> "admit",
  actor |-> "sea", kernel |-> TRUE ]
/\\ reports = (a1 :> "pending" @@ a2 :> "pending")
/\\ remands = 0


STATE_3 ==
/\\ st = "admitted"
/\\ last = [ event |-> "admit",
  actor |-> "sea", kernel |-> TRUE ]
/\\ reports = (a1 :> "pending" @@ a2 :> "pending")
/\\ remands = 0

=================================================
"""


def test_a_tlc_trace_file_is_parsed_into_steps_dropping_the_final_stutter() -> None:
    steps = to_steps(parse_states(TRACE_FILE))

    assert steps == [
        {
            "event": "file_dia",
            "actor": "titular",
            "state": "filed",
            "kernel": True,
            "spec": {"reports": {"a1": "pending", "a2": "pending"}, "remands": 0},
        },
        {
            "event": "admit",
            "actor": "sea",
            "state": "admitted",
            "kernel": True,
            "spec": {"reports": {"a1": "pending", "a2": "pending"}, "remands": 0},
        },
    ]


def test_tlc_error_trace_states_are_parsed_like_trace_files() -> None:
    out = (
        "Error: Invariant IceOnlyOnSettledReports is violated.\n"
        "Error: The behavior up to this point is:\n"
        "State 1: <Initial predicate>\n"
        '/\\ st = "filed"\n'
        "/\\ claimed = [titular |-> FALSE, citizen |-> TRUE]\n"
        "\n"
        "State 2: <Admit line 160, col 5 to line 164, col 73 of module SeiaProcedure>\n"
        '/\\ st = "admitted"\n'
        "/\\ claimed = [titular |-> FALSE, citizen |-> TRUE]\n"
        "\n"
        "1201 states generated\n"
    )

    states = parse_states(out)

    assert states == [
        {"st": "filed", "claimed": {"titular": False, "citizen": True}},
        {"st": "admitted", "claimed": {"titular": False, "citizen": True}},
    ]
