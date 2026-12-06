"""Which formal CI jobs a change needs: `lean` and `tla` run only when their inputs change.

Skipping them otherwise is not a looser gate: each still runs on every change to what it checks,
and always on a push to dev or main.
"""

import pytest

from scripts.checks import formal_changes


@pytest.mark.parametrize(
    "path",
    [
        "formal/lean/Seia/Phase5.lean",
        "formal/lean/lean-toolchain",
        "formal/lean/lake-manifest.json",
        "scripts/gen_fsm.py",
        "apps/platform/api/platform_api/services/seia_fsm_gen.py",
        "Makefile",
        ".github/workflows/ci.yml",
    ],
)
def test_a_kernel_input_runs_lean(path: str) -> None:
    assert formal_changes.needed([path])["lean"] is True


@pytest.mark.parametrize(
    "path",
    [
        "specs/seia_procedure/SeiaProcedure.tla",
        "specs/case_writer/CaseWriter_buggy.cfg",
        "scripts/checks/tla_check.sh",
        "scripts/tla_replay/replay.py",
        "tests/kernel/test_tla_replay.py",
        ".github/workflows/ci.yml",
    ],
)
def test_a_spec_or_replay_input_runs_tla(path: str) -> None:
    assert formal_changes.needed([path])["tla"] is True


def test_other_changes_skip_both() -> None:
    changed = ["apps/platform/web/src/App.tsx", "docs/adr/0026-legal-clock.md", "tests/platform/test_cases.py"]
    assert formal_changes.needed(changed) == {"lean": False, "tla": False}


def test_a_lookalike_path_does_not_match() -> None:
    assert formal_changes.needed(["docs/formal/notes.md", "scripts/gen_fsm.py.bak"]) == {"lean": False, "tla": False}


def test_main_prints_github_outputs(capsys: pytest.CaptureFixture[str]) -> None:
    assert formal_changes.main(["specs/x.tla"]) == 0
    assert capsys.readouterr().out.splitlines() == ["lean=false", "tla=true"]


def test_always_runs_both(capsys: pytest.CaptureFixture[str]) -> None:
    assert formal_changes.main(["--all"]) == 0
    assert capsys.readouterr().out.splitlines() == ["lean=true", "tla=true"]
