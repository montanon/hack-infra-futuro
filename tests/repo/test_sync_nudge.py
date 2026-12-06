"""``sync_nudge.py`` tells a new session which branches fell behind, and never blocks one (ADR-0013)."""

from __future__ import annotations

import importlib.util
import json
import subprocess
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

ROOT = Path(__file__).resolve().parents[2]
HOOK = ROOT / ".agents" / "hooks" / "sync_nudge.py"


def _load() -> Any:
    spec = importlib.util.spec_from_file_location("sync_nudge", HOOK)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


nudge = _load()


def _git(cwd: Path, *args: str) -> str:
    return subprocess.run(["git", *args], cwd=cwd, check=True, capture_output=True, text=True).stdout.strip()


def _commit(cwd: Path, name: str) -> None:
    (cwd / name).write_text(name, encoding="utf-8")
    _git(cwd, "add", name)
    _git(cwd, "commit", "-qm", name)


@pytest.fixture
def clone(tmp_path: Path) -> Path:
    """A clone whose origin has `dev` and a personal branch `seba` level with it."""
    origin, work = tmp_path / "origin.git", tmp_path / "work"
    _git(tmp_path, "init", "-q", "--bare", "-b", "dev", str(origin))
    _git(tmp_path, "clone", "-q", str(origin), str(work))
    for key, value in (("user.name", "t"), ("user.email", "t@example.test"), ("commit.gpgsign", "false")):
        _git(work, "config", key, value)
    _git(work, "switch", "-q", "-c", "dev")
    _commit(work, "base")
    _git(work, "push", "-q", "origin", "dev", "dev:seba")
    _git(work, "fetch", "-q")
    _git(work, "config", "hif.person", "seba")
    # Each test is one run of the hook: start its time budget as `_main` does. The budget
    # set at import is spent once the full suite has run for 15 s (HIF-71).
    nudge._deadline[0] = nudge.time.monotonic() + nudge.BUDGET
    return work


def _advance_dev(work: Path, name: str = "dev-only") -> None:
    _git(work, "switch", "-q", "dev")
    _commit(work, name)
    _git(work, "push", "-q", "origin", "dev")


def test_in_sync_says_nothing(clone: Path) -> None:
    _git(clone, "switch", "-q", "-c", "feat/x", "origin/seba")
    assert nudge.nudges(str(clone)) == []


@pytest.fixture
def late(monkeypatch: pytest.MonkeyPatch) -> None:
    """The hook's clock reads a minute after this module was imported, as in the full suite (HIF-71)."""
    real = nudge.time.monotonic
    monkeypatch.setattr(nudge, "time", SimpleNamespace(monotonic=lambda: real() + 60))


def test_a_test_running_long_after_import_still_reads_git(late: None, clone: Path) -> None:
    # `late` must come before `clone`: pytest builds them in argument order, and `clone`
    # must start the budget on the shifted clock.
    _git(clone, "switch", "-q", "-c", "feat/x", "origin/seba")
    assert nudge.nudges(str(clone)) == []


def test_personal_branch_behind_dev_with_nothing_of_its_own_gets_a_fast_forward(clone: Path) -> None:
    _advance_dev(clone)
    _git(clone, "switch", "-q", "-c", "feat/x", "origin/seba")
    lines = nudge.nudges(str(clone))
    assert any("`seba` is 1 commit behind `dev`" in line for line in lines)
    assert any("git push origin origin/dev:seba" in line for line in lines)


def test_personal_branch_with_unreleased_work_gets_a_merge_not_a_fast_forward(clone: Path) -> None:
    _git(clone, "switch", "-q", "-c", "seba", "origin/seba")
    _commit(clone, "seba-only")
    _git(clone, "push", "-q", "origin", "seba")
    _advance_dev(clone)
    text = "\n".join(nudge.nudges(str(clone)))
    assert "`seba` is 1 commit behind `dev`" in text
    assert "git merge origin/dev" in text
    assert "origin/dev:seba" not in text


def test_work_branch_missing_personal_branch_commits(clone: Path) -> None:
    _git(clone, "switch", "-q", "-c", "feat/old", "origin/seba")
    _git(clone, "switch", "-q", "-c", "seba", "origin/seba")
    _commit(clone, "released-to-seba")
    _git(clone, "push", "-q", "origin", "seba")
    _git(clone, "switch", "-q", "feat/old")
    text = "\n".join(nudge.nudges(str(clone)))
    assert "`feat/old` is missing 1 commit from `seba`" in text
    assert "git merge origin/seba" in text


def test_branch_behind_its_upstream_is_told_to_pull(clone: Path) -> None:
    _git(clone, "switch", "-q", "dev")
    _git(clone, "reset", "-q", "--hard", "HEAD")
    _advance_dev(clone)
    _git(clone, "reset", "-q", "--hard", "HEAD~1")
    text = "\n".join(nudge.nudges(str(clone)))
    assert "`dev` is 1 commit behind `origin/dev`" in text
    assert "git pull --ff-only" in text


def test_no_person_set_asks_for_it(clone: Path) -> None:
    _git(clone, "config", "--unset", "hif.person")
    text = "\n".join(nudge.nudges(str(clone)))
    assert "git config hif.person" in text


def test_hook_mode_prints_session_context_and_a_line_for_the_person(
    clone: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    _advance_dev(clone)
    monkeypatch.chdir(clone)
    assert nudge.main(["--hook", "--no-fetch"]) == 0
    out = json.loads(capsys.readouterr().out)
    assert out["hookSpecificOutput"]["hookEventName"] == "SessionStart"
    assert "behind `dev`" in out["hookSpecificOutput"]["additionalContext"]
    assert "behind" in out["systemMessage"]


def test_hook_mode_is_silent_when_in_sync(
    clone: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.chdir(clone)
    assert nudge.main(["--hook", "--no-fetch"]) == 0
    assert capsys.readouterr().out == ""


def test_outside_a_repository_never_blocks(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.chdir(tmp_path)
    assert nudge.main(["--hook"]) == 0
    assert capsys.readouterr().out == ""


def test_wired_as_a_session_start_hook() -> None:
    settings = json.loads((ROOT / ".claude" / "settings.json").read_text(encoding="utf-8"))
    assert ".agents/hooks/sync_nudge.py" in json.dumps(settings["hooks"]["SessionStart"])


def test_on_the_personal_branch_suggests_a_local_fast_forward(clone: Path) -> None:
    _advance_dev(clone)
    _git(clone, "switch", "-q", "-c", "seba", "--track", "origin/seba")
    text = "\n".join(nudge.nudges(str(clone)))
    assert "git merge --ff-only origin/dev && git push" in text
    assert "missing" not in text


def test_a_branch_that_already_landed_is_told_to_start_fresh(clone: Path) -> None:
    _git(clone, "switch", "-q", "-c", "feat/done", "origin/seba")
    _commit(clone, "done")
    _git(clone, "switch", "-q", "-c", "seba", "origin/seba")
    _git(clone, "merge", "-q", "--no-ff", "-m", "land", "feat/done")
    _git(clone, "push", "-q", "origin", "seba")
    _git(clone, "switch", "-q", "feat/done")
    text = "\n".join(nudge.nudges(str(clone)))
    assert "`feat/done` has already landed in `seba`" in text
    assert "git merge origin/seba" not in text


def test_detached_head_still_checks_the_personal_branch(clone: Path) -> None:
    _advance_dev(clone)
    _git(clone, "switch", "-q", "--detach", "origin/seba")
    lines = nudge.nudges(str(clone))
    assert len(lines) == 1 and "`seba` is 1 commit behind `dev`" in lines[0]


def test_a_person_without_a_remote_branch_gets_no_branch_nudge(clone: Path) -> None:
    _git(clone, "config", "hif.person", "ricky")
    _git(clone, "switch", "-q", "-c", "feat/x", "origin/dev")
    assert nudge.nudges(str(clone)) == []


def test_hook_mode_without_a_person_asks_for_it(
    clone: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    _git(clone, "config", "--unset", "hif.person")
    monkeypatch.chdir(clone)
    assert nudge.main(["--hook", "--no-fetch"]) == 0
    assert "git config hif.person" in json.loads(capsys.readouterr().out)["systemMessage"]


def test_an_unreachable_origin_never_blocks(
    clone: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    _git(clone, "remote", "set-url", "origin", str(clone.parent / "gone.git"))
    monkeypatch.chdir(clone)
    assert nudge.main(["--hook"]) == 0
    assert capsys.readouterr().out == ""


def test_an_internal_error_never_blocks(
    clone: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    def boom(_cwd: object) -> list[str]:
        raise RuntimeError("unexpected")

    monkeypatch.setattr(nudge, "nudges", boom)
    monkeypatch.chdir(clone)
    assert nudge.main(["--hook", "--no-fetch"]) == 0
    assert capsys.readouterr().out == ""


def test_the_suggested_fast_forward_passes_the_push_guard() -> None:
    guard = ROOT / ".agents" / "hooks" / "bash_guard.py"
    event = {"tool_name": "Bash", "tool_input": {"command": "git push origin origin/dev:seba"}}
    run = subprocess.run(["python3", str(guard)], check=False, input=json.dumps(event), capture_output=True, text=True)
    assert run.returncode == 0, run.stdout + run.stderr


def test_hook_timeout_covers_the_run_budget() -> None:
    settings = json.loads((ROOT / ".claude" / "settings.json").read_text(encoding="utf-8"))
    hooks = [h for g in settings["hooks"]["SessionStart"] for h in g["hooks"] if "sync_nudge.py" in h["command"]]
    assert hooks and hooks[0]["timeout"] > nudge.BUDGET > nudge.FETCH_TIMEOUT
