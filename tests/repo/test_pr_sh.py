"""``.agents/scripts/pr.sh`` handles stacked PRs (ADR-0010).

``sync`` must not merge the base into a stacked PR (a stack needs linear history; ``gh stack
sync`` rebases it instead), and ``ready-stack`` runs the hand-over gate on every layer of a
stack. ``gh`` is replaced by a fake on ``PATH`` that answers from a JSON fixture and logs every
call; ``--jq`` filters go through the real ``jq``. No network.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
PR_SH = REPO_ROOT / ".agents" / "scripts" / "pr.sh"

pytestmark = pytest.mark.skipif(shutil.which("jq") is None, reason="pr.sh needs jq")

FAKE_GH = r"""
import json, os, subprocess, sys

state = json.load(open(os.environ["FAKE_GH_STATE"]))
with open(os.environ["FAKE_GH_LOG"], "a") as log:
    log.write(" ".join(sys.argv[1:]) + "\n")
args = sys.argv[1:]

def opt(name):
    return args[args.index(name) + 1] if name in args else None

def pr(n):
    return next(p for p in state["prs"] if str(p["number"]) == str(n))

def emit(value):
    expr = opt("--jq")
    text = json.dumps(value)
    if expr is None:
        print(text)
    else:
        print(subprocess.run(["jq", "-r", expr], input=text, capture_output=True, text=True, check=True).stdout, end="")

if args[:2] == ["repo", "view"]:
    emit({"nameWithOwner": "o/r", "defaultBranchRef": {"name": state.get("default", "main")}})
elif args[:2] == ["pr", "view"]:
    emit(pr(args[2]))
elif args[:2] == ["pr", "list"]:
    rows = state["prs"]
    if opt("--head"):
        rows = [p for p in rows if p["headRefName"] == opt("--head")]
    fields = opt("--json").split(",")
    emit([{f: p[f] for f in fields} for p in rows])
elif args[:2] == ["pr", "checks"]:
    emit(pr(args[2])["checks"])
elif args[:2] == ["pr", "update-branch"]:
    pass
elif args[0] == "api" and "/compare/" in args[1]:
    head = args[1].split("...", 1)[1]
    emit({"behind_by": next(p["behind"] for p in state["prs"] if p["headRefName"] == head)})
elif args[:2] == ["api", "graphql"]:
    emit({"data": {"repository": {"pullRequest": {"reviewThreads": {"nodes": []}}}}})
else:
    sys.exit(f"fake gh: unexpected {args}")
"""


def _pr(number: int, head: str, base: str, behind: int = 0, red: bool = False) -> dict[str, object]:
    return {
        "number": number,
        "headRefName": head,
        "baseRefName": base,
        "state": "OPEN",
        "mergeable": "MERGEABLE",
        "isDraft": False,
        "behind": behind,
        "checks": [{"name": "python", "bucket": "fail" if red else "pass"}],
    }


def _run(
    tmp_path: Path, prs: list[dict[str, object]], *args: str, default: str = "main"
) -> tuple[subprocess.CompletedProcess[str], str]:
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    gh = bin_dir / "gh"
    gh.write_text(f"#!{sys.executable}\n{FAKE_GH}", encoding="utf-8")
    gh.chmod(0o755)
    state, log = tmp_path / "state.json", tmp_path / "gh.log"
    state.write_text(json.dumps({"prs": prs, "default": default}), encoding="utf-8")
    env = {
        **os.environ,
        "PATH": f"{bin_dir}{os.pathsep}{os.environ['PATH']}",
        "FAKE_GH_STATE": str(state),
        "FAKE_GH_LOG": str(log),
    }
    result = subprocess.run(["bash", str(PR_SH), *args], capture_output=True, text=True, env=env, check=False)
    return result, log.read_text(encoding="utf-8") if log.exists() else ""


# A two-layer stack (#11 on main, #12 on #11's branch) and one ordinary PR (#20).
STACK = [_pr(11, "feat/x-1-api", "main", behind=2), _pr(12, "feat/x-2-ui", "feat/x-1-api", behind=1)]
PLAIN = _pr(20, "feat/y", "main", behind=3)


def test_sync_skips_every_layer_of_a_stack_and_still_updates_an_ordinary_pr(tmp_path: Path) -> None:
    result, log = _run(tmp_path, [*STACK, PLAIN], "sync")
    assert "#11 stacked" in result.stdout, result.stdout + result.stderr
    assert "#12 stacked" in result.stdout
    assert "pr update-branch 20" in log
    assert "pr update-branch 11" not in log
    assert "pr update-branch 12" not in log


def test_ready_stack_runs_the_gate_on_every_layer_and_passes_when_all_are_ready(tmp_path: Path) -> None:
    layers = [_pr(11, "feat/x-1-api", "main"), _pr(12, "feat/x-2-ui", "feat/x-1-api")]
    result, _ = _run(tmp_path, layers, "ready-stack", "12")
    assert result.returncode == 0, result.stdout + result.stderr
    assert "READY #12" in result.stdout
    assert "READY #11" in result.stdout


def test_ready_stack_fails_when_a_lower_layer_is_not_ready(tmp_path: Path) -> None:
    layers = [_pr(11, "feat/x-1-api", "main", red=True), _pr(12, "feat/x-2-ui", "feat/x-1-api")]
    result, _ = _run(tmp_path, layers, "ready-stack", "12")
    assert result.returncode != 0
    assert "READY #12" in result.stdout
    assert "READY #11" not in result.stdout


# ADR-0011: work lands in `dev` (the default branch); `main` only receives `dev -> main` PRs.
RELEASE = _pr(30, "dev", "main", behind=1)
ON_DEV = _pr(21, "feat/z", "dev", behind=2)


def test_a_release_pr_and_the_feature_prs_on_dev_are_not_a_stack(tmp_path: Path) -> None:
    result, log = _run(tmp_path, [RELEASE, ON_DEV], "sync", default="dev")
    assert "stacked" not in result.stdout, result.stdout + result.stderr
    assert "pr update-branch 21" in log
    assert "pr update-branch 30" in log


def test_ready_on_a_release_pr_does_not_call_it_a_stack(tmp_path: Path) -> None:
    result, _ = _run(tmp_path, [_pr(30, "dev", "main"), ON_DEV], "ready", "30", default="dev")
    assert result.returncode == 0, result.stdout + result.stderr
    assert "stack:" not in result.stdout
    assert "READY #30" in result.stdout


def test_ready_stack_stops_at_dev(tmp_path: Path) -> None:
    layers = [_pr(11, "feat/x-1-api", "dev"), _pr(12, "feat/x-2-ui", "feat/x-1-api"), _pr(30, "dev", "main")]
    result, _ = _run(tmp_path, layers, "ready-stack", "12", default="dev")
    assert result.returncode == 0, result.stdout + result.stderr
    assert "2 layer(s)" in result.stdout
    assert "layer #30" not in result.stdout


# ADR-0013: each person's branch (`ricky`, `seba`, `alonso`) is a trunk for that person's stacks;
# it reaches `dev` through a `<person> -> dev` release PR, which is never a stack layer.
PERSONAL_RELEASE = _pr(40, "seba", "dev", behind=1)
ON_SEBA = _pr(41, "feat/s-1-api", "seba")
ON_SEBA_TOP = _pr(42, "feat/s-2-ui", "feat/s-1-api")


def test_a_personal_release_pr_is_not_a_stack_layer(tmp_path: Path) -> None:
    prs = [PERSONAL_RELEASE, ON_SEBA, ON_SEBA_TOP]
    result, _ = _run(tmp_path, prs, "ready", "40", default="dev")
    assert "stack:" not in result.stdout, result.stdout + result.stderr


def test_sync_merges_dev_into_a_personal_branch(tmp_path: Path) -> None:
    result, log = _run(tmp_path, [PERSONAL_RELEASE, ON_SEBA, ON_SEBA_TOP], "sync", "40", default="dev")
    assert "stacked" not in result.stdout, result.stdout + result.stderr
    assert "pr update-branch 40" in log


def test_ready_stack_stops_at_the_personal_branch(tmp_path: Path) -> None:
    result, _ = _run(tmp_path, [PERSONAL_RELEASE, ON_SEBA, ON_SEBA_TOP], "ready-stack", "42", default="dev")
    assert result.returncode == 0, result.stdout + result.stderr
    assert "2 layer(s)" in result.stdout
    assert "layer #40" not in result.stdout


# HIF-76: a `dev -> seba` sync PR keeps the personal branch current with the trunk. Its own
# unreleased commits always count as "behind", so the behind check is skipped; the rest of the
# gate (state, draft, conflicts, threads, checks) still applies.
DEV_TO_SEBA = _pr(60, "dev", "seba", behind=5)


def test_ready_skips_the_behind_check_on_a_trunk_to_personal_sync_pr(tmp_path: Path) -> None:
    result, _ = _run(tmp_path, [DEV_TO_SEBA], "ready", "60", default="dev")
    assert result.returncode == 0, result.stdout + result.stderr
    assert "behind base: skipped" in result.stdout
    assert "READY #60" in result.stdout


def test_a_trunk_to_personal_sync_pr_is_not_ready_with_a_failing_check(tmp_path: Path) -> None:
    red_sync = {**DEV_TO_SEBA, "checks": [{"name": "python", "bucket": "fail"}]}
    result, _ = _run(tmp_path, [red_sync], "ready", "60", default="dev")
    assert result.returncode != 0
    assert "READY #60" not in result.stdout


def test_a_feature_pr_on_a_personal_branch_still_checks_behind(tmp_path: Path) -> None:
    behind = _pr(61, "feat/s-3-x", "seba", behind=2)
    result, _ = _run(tmp_path, [behind], "ready", "61", default="dev")
    assert result.returncode != 0
    assert "behind base: 2" in result.stdout
    assert "READY #61" not in result.stdout


def test_a_draft_pr_is_not_ready(tmp_path: Path) -> None:
    # ADR-0015: work starts as a draft PR; hand-over means `gh pr ready` first.
    draft = {**_pr(50, "feat/hif-50-x", "seba"), "isDraft": True}
    result, _ = _run(tmp_path, [draft], "ready", "50", default="dev")
    assert result.returncode != 0
    assert "draft: yes" in result.stdout
    assert "READY #50" not in result.stdout
