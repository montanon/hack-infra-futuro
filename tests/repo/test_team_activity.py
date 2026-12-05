"""``team_activity.py`` groups open PRs by person and never blocks a session (ADR-0015)."""

from __future__ import annotations

import importlib.util
import json
import subprocess
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pytest

ROOT = Path(__file__).resolve().parents[2]
HOOK = ROOT / ".agents" / "hooks" / "team_activity.py"
NOW = datetime(2026, 12, 5, 22, 0, tzinfo=UTC)


def _load() -> Any:
    spec = importlib.util.spec_from_file_location("team_activity", HOOK)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


activity = _load()


def _pr(n: int, head: str, base: str, *, draft: bool = True, at: str = "2026-12-05T21:50:00Z") -> dict[str, Any]:
    return {
        "number": n,
        "title": f"HIF-{n}: work",
        "headRefName": head,
        "baseRefName": base,
        "isDraft": draft,
        "author": {"login": "someone"},
        "updatedAt": at,
        "url": f"https://example.test/{n}",
    }


def _sections(text: str) -> dict[str, str]:
    parts = text.split("\n## ")[1:]
    return {p.split("\n", 1)[0]: p for p in parts}


def test_a_stack_is_listed_under_the_person_whose_branch_it_sits_on() -> None:
    prs = [_pr(11, "feat/hif-11-api", "seba"), _pr(12, "feat/hif-12-ui", "feat/hif-11-api")]
    sections = _sections(activity.render(prs, NOW))
    assert "#11" in sections["seba"]
    assert "#12" in sections["seba"]


def test_release_prs_are_grouped_apart_from_work() -> None:
    prs = [_pr(20, "ricky", "dev", draft=False), _pr(21, "dev", "main", draft=False), _pr(22, "feat/x", "ricky")]
    sections = _sections(activity.render(prs, NOW))
    assert "#20" in sections["releases"]
    assert "#21" in sections["releases"]
    assert "#22" in sections["ricky"]


def test_a_pr_straight_into_dev_shows_up_as_other() -> None:
    sections = _sections(activity.render([_pr(30, "feat/stray", "dev")], NOW))
    assert "#30" in sections["other"]


def test_each_pr_says_whether_it_is_a_draft_and_how_fresh_it_is() -> None:
    text = activity.render([_pr(40, "feat/a", "alonso", at="2026-12-05T19:00:00Z")], NOW)
    assert "(draft; feat/a -> alonso; 3h ago)" in text


def test_no_open_prs_says_so() -> None:
    assert "nobody has work in flight" in activity.render([], NOW)


def test_the_hook_puts_the_list_in_the_session_context(capsys: pytest.CaptureFixture[str]) -> None:
    assert activity.main(["--hook"], prs=[_pr(50, "feat/b", "seba")], now=NOW) == 0
    out = json.loads(capsys.readouterr().out)["hookSpecificOutput"]
    assert out["hookEventName"] == "SessionStart"
    assert "#50" in out["additionalContext"]


def test_the_hook_stays_silent_and_passes_when_gh_fails(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr(activity, "open_prs", lambda: None)
    assert activity.main(["--hook"]) == 0
    assert capsys.readouterr().out == ""


def test_claude_code_runs_the_hook_at_session_start() -> None:
    settings = json.loads((ROOT / ".claude" / "settings.json").read_text(encoding="utf-8"))
    assert ".agents/hooks/team_activity.py" in json.dumps(settings["hooks"]["SessionStart"])


@pytest.mark.parametrize(
    "prs",
    [
        [{"number": 1}],
        [{**_pr(2, "feat/a", "seba"), "updatedAt": None}],
        ["x"],
    ],
)
def test_the_hook_stays_silent_on_malformed_pr_data(prs: list[Any], capsys: pytest.CaptureFixture[str]) -> None:
    assert activity.main(["--hook"], prs=prs, now=NOW) == 0
    assert capsys.readouterr().out == ""


def test_the_hook_runs_under_the_oldest_python3_a_mac_ships(tmp_path: Path) -> None:
    # macOS /usr/bin/python3 is 3.9: no datetime.UTC, no "Z" in fromisoformat.
    system = Path("/usr/bin/python3")
    if not system.exists():
        pytest.skip("no system python3")
    code = (
        "import importlib.util, sys, datetime;"
        f"spec = importlib.util.spec_from_file_location('ta', {str(HOOK)!r});"
        "m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m);"
        "pr = {'number': 1, 'title': 't', 'headRefName': 'feat/a', 'baseRefName': 'seba', 'isDraft': True,"
        " 'author': {}, 'updatedAt': '2026-12-05T21:50:00Z', 'url': ''};"
        "now = datetime.datetime(2026, 12, 5, 22, 0, tzinfo=datetime.timezone.utc);"
        "print(m.render([pr], now))"
    )
    result = subprocess.run([str(system), "-c", code], capture_output=True, text=True, check=False)
    assert result.returncode == 0, result.stderr
    assert "10m ago" in result.stdout
