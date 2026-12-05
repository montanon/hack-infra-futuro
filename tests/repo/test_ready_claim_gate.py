"""The Stop hook sends a turn back once when it calls a PR ready without a passing ``pr.sh ready``.

Exercised as the process Claude Code spawns (JSON on stdin, a transcript file on disk), plus a
table of sentences for the claim matcher. No network: ``pr.sh`` itself is never run, only its
``READY #N`` line is asserted to exist, since that line is the contract the hook reads.
"""

from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
HOOK = REPO_ROOT / ".agents" / "hooks" / "ready_claim_gate.py"
PR_SH = REPO_ROOT / ".agents" / "scripts" / "pr.sh"
SETTINGS = REPO_ROOT / ".claude" / "settings.json"


def _load():
    spec = importlib.util.spec_from_file_location("ready_claim_gate", HOOK)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


gate = _load()


def _human(text: str) -> dict:
    return {"type": "user", "message": {"role": "user", "content": text}}


def _assistant(text: str) -> dict:
    return {"type": "assistant", "message": {"role": "assistant", "content": [{"type": "text", "text": text}]}}


def _bash(command: str, output: str, *, error: bool = False) -> list[dict]:
    use = {"type": "tool_use", "id": "t1", "name": "Bash", "input": {"command": command}}
    result = {"type": "tool_result", "tool_use_id": "t1", "content": output, "is_error": error}
    return [
        {"type": "assistant", "message": {"role": "assistant", "content": [use]}},
        {"type": "user", "message": {"role": "user", "content": [result]}},
    ]


PASS_OUTPUT = "state: OPEN\nunresolved threads: 0\nchecks not passing: none\nREADY #3619\n"


def _run(records: list[dict], tmp_path: Path, **payload) -> subprocess.CompletedProcess[str]:
    transcript = tmp_path / "t.jsonl"
    transcript.write_text("\n".join(json.dumps(r) for r in records) + "\n", encoding="utf-8")
    body = json.dumps({"transcript_path": str(transcript), **payload})
    return subprocess.run(
        [sys.executable, str(HOOK)], input=body, text=True, capture_output=True, check=False, timeout=30
    )


def _blocked(result: subprocess.CompletedProcess[str]) -> bool:
    assert result.returncode == 0, result.stderr
    return bool(result.stdout.strip()) and json.loads(result.stdout)["decision"] == "block"


def test_a_ready_claim_without_proof_is_sent_back(tmp_path: Path) -> None:
    result = _run([_human("ship it"), _assistant("PR #3619 is ready to merge.")], tmp_path)
    assert _blocked(result)
    assert "pr.sh ready 3619" in json.loads(result.stdout)["reason"]


def test_a_passing_pr_sh_ready_this_turn_lets_the_claim_through(tmp_path: Path) -> None:
    records = [_human("ship it"), *_bash("bash .agents/scripts/pr.sh ready 3619", PASS_OUTPUT)]
    records.append(_assistant("PR #3619 is ready to merge."))
    assert not _blocked(_run(records, tmp_path))


def test_proof_from_an_earlier_turn_does_not_count(tmp_path: Path) -> None:
    records = [_human("check it"), *_bash("pr.sh ready 3619", PASS_OUTPUT), _assistant("Checked.")]
    records += [_human("and now?"), _assistant("PR #3619 is ready to merge.")]
    assert _blocked(_run(records, tmp_path))


def test_a_failed_or_other_pr_check_is_not_proof(tmp_path: Path) -> None:
    failed = [_human("go"), *_bash("pr.sh ready 3619", PASS_OUTPUT, error=True), _assistant("#3619 is ready to merge.")]
    assert _blocked(_run(failed, tmp_path))
    other = [_human("go"), *_bash("pr.sh ready 3619", PASS_OUTPUT), _assistant("#3620 is ready for your review.")]
    assert _blocked(_run(other, tmp_path))


def test_an_unnamed_claim_needs_some_passing_check(tmp_path: Path) -> None:
    assert _blocked(_run([_human("go"), _assistant("The PR is ready for your review.")], tmp_path))
    records = [_human("go"), *_bash("pr.sh ready 3619", PASS_OUTPUT), _assistant("The PR is ready for your review.")]
    assert not _blocked(_run(records, tmp_path))


def test_a_second_stop_is_never_blocked(tmp_path: Path) -> None:
    records = [_human("go"), _assistant("PR #3619 is ready to merge.")]
    assert not _blocked(_run(records, tmp_path, stop_hook_active=True))


def test_garbage_input_lets_the_stop_through() -> None:
    result = subprocess.run([sys.executable, str(HOOK)], input="not json", text=True, capture_output=True, check=False)
    assert result.returncode == 0 and not result.stdout.strip()


@pytest.mark.parametrize(
    "text",
    [
        "PR #12 is not ready to merge yet: two threads are open.",
        "Is #12 ready to merge?",
        "I'll tell you as soon as #12 is ready to merge.",
        "Once CI is green, #12 is ready for your review.",
        "All six mergeable PRs are now merged to dev.",
        "Nothing here mentions a pull request at all.",
        "No PR is ready to merge yet.",
        "None of the open PRs are ready to merge.",
    ],
)
def test_negations_questions_and_plans_are_not_claims(text: str) -> None:
    assert gate.claimed_prs(text) is None


@pytest.mark.parametrize(
    ("text", "prs"),
    [
        ("PR #3619 is ready to merge.", {"3619"}),
        ("**#2049 is ready for your review and GO.**", {"2049"}),
        ("Both #10 and #11 are open and mergeable.", {"10", "11"}),
        ("Otherwise the PR is ready to merge.", set()),
        ("#10 is merged, and #11 is ready to merge.", {"11"}),
        ("#10 is still red; #11 is ready for your review.", {"11"}),
    ],
)
def test_claims_name_the_prs_they_cover(text: str, prs: set[str]) -> None:
    assert gate.claimed_prs(text) == prs


def test_pr_sh_prints_the_line_the_hook_reads() -> None:
    assert 'echo "READY #$pr"' in PR_SH.read_text(encoding="utf-8")


def test_settings_wire_the_stop_hook() -> None:
    stop = json.dumps(json.loads(SETTINGS.read_text(encoding="utf-8"))["hooks"]["Stop"])
    assert ".agents/hooks/ready_claim_gate.py" in stop


@pytest.mark.skipif(not Path("/usr/bin/python3").exists(), reason="no system python3")
def test_hook_runs_under_the_system_python3(tmp_path: Path) -> None:
    """The hook command is a bare `python3`; on macOS that can be the stock 3.9."""
    transcript = tmp_path / "t.jsonl"
    transcript.write_text(json.dumps(_human("go")) + "\n" + json.dumps(_assistant("#5 is ready to merge.")) + "\n")
    result = subprocess.run(
        ["/usr/bin/python3", str(HOOK)],
        input=json.dumps({"transcript_path": str(transcript)}),
        text=True,
        capture_output=True,
        check=False,
        timeout=30,
    )
    assert result.returncode == 0 and json.loads(result.stdout)["decision"] == "block", result.stderr
