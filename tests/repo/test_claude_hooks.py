"""The committed Claude Code hooks (``.agents/hooks/``) block what they claim to block.

Claude Code blocks a tool call only when a PreToolUse hook exits 2; any other non-zero exit is
a non-blocking error and the command runs. So every case here asserts the exact exit code, and
the guard is exercised both as a function (table of commands) and as the process Claude Code
spawns (JSON on stdin, real ``git`` repo for the current-branch lookup).

No app imports, no DB, no network: the ``gh pr view`` base lookup is injected.
"""

from __future__ import annotations

import importlib.util
import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
HOOKS = REPO_ROOT / ".agents" / "hooks"
GUARD = HOOKS / "bash_guard.py"
RUFF_HOOK = HOOKS / "ruff_on_edit.py"
SETTINGS = REPO_ROOT / ".claude" / "settings.json"


def _load_guard():
    spec = importlib.util.spec_from_file_location("bash_guard", GUARD)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules.setdefault("bash_guard", module)
    spec.loader.exec_module(module)
    return module


guard = _load_guard()

# Built from parts so this file's own text never reads as a destructive command to a guard.
PUSH = "git " + "push"


def _refusal(command: str, branch: str = "feat/work", base: str | None = "dev") -> str | None:
    return guard.refusal(command, cwd=None, current_branch=lambda _cwd: branch, pr_base=lambda _args: base)


# --- force pushes ------------------------------------------------------------------

BLOCKED_PUSHES = [
    f"{PUSH} -fu origin main",
    f"{PUSH} -uf origin main",
    f"{PUSH} origin +HEAD:main",
    f"{PUSH} origin +dev:main",
    f"{PUSH} origin +refs/heads/dev:refs/heads/main",
    f"{PUSH} --mirror origin",
    f"{PUSH} origin :main",
    f"{PUSH} --delete origin main",
    f"{PUSH} origin --delete dev",
    f"{PUSH} -d origin dev",
    f"{PUSH} --force-with-lease origin dev",
    f"{PUSH} --force origin main",
    f"{PUSH} origin main --force",
    f"{PUSH} origin +main",
    PUSH.replace("git ", "git -C /tmp/x ") + " -f origin main",
    f"cd /tmp && {PUSH} -f origin dev",
    f"git status\n{PUSH} -f origin main",
    f"bash -c '{PUSH} -f origin main'",
    f"bash -x -c '{PUSH} -f origin main'",
    f"bash -ec '{PUSH} -f origin main'",
    f'echo "$({PUSH} -f origin main)"',
    f"FOO=1 {PUSH} -f origin master",
    f"{PUSH} -f origin main 2>&1 | tail -5",
    f"{PUSH} --prune origin refs/heads/*:refs/heads/*",
    # No CLI refspec: the configured push refspec (possibly a wildcard) decides what is pruned.
    f"{PUSH} --prune origin",
    f"{PUSH} --prune",
    f"{PUSH} --repo=origin --prune",
    f"{PUSH} --force --all origin",
    # A heredoc or pipe that feeds an executing interpreter is code, not data.
    f"bash <<'EOF'\n{PUSH} -f origin main\nEOF",
    f"sh -s <<EOF\n{PUSH} --force origin dev\nEOF",
    f"zsh - <<EOF\n{PUSH} --force origin dev\nEOF",
    f"echo '{PUSH} -f origin main' | bash",
    f"python3 - <<'EOF'\nimport os\nos.system('{PUSH} -f origin main')\nEOF",
    f"python3 -c \"import os; os.system('{PUSH} -f origin main')\"",
    f"uv run --no-sync python -c \"import os; os.system('{PUSH} -f origin main')\"",
    # Reserved words and grouping in front of the command.
    f"{{ {PUSH} -f origin main; }}",
    f"if true; then {PUSH} -f origin main; fi",
    f"! {PUSH} -f origin main",
    f"while true; do {PUSH} -f origin main; done",
    f"({PUSH} -f origin main)",
    f"for b in x; do {PUSH} --delete origin dev; done",
    # --repo names the remote, so every positional is a refspec.
    f"{PUSH} --repo=origin --force main",
    f"{PUSH} --repo origin --delete main",
]


@pytest.mark.parametrize("command", BLOCKED_PUSHES)
def test_destructive_push_to_a_protected_branch_is_blocked(command: str) -> None:
    assert _refusal(command), command


def test_force_push_with_no_refspec_is_judged_by_the_current_branch() -> None:
    assert _refusal(f"{PUSH} --force", branch="main")
    assert _refusal(f"{PUSH} -f origin", branch="dev")
    assert _refusal(f"{PUSH} origin +HEAD", branch="main")
    assert _refusal(f"{PUSH} --force", branch="feat/main-menu") is None


@pytest.mark.parametrize("person", ["ricky", "seba", "alonso", "trini"])
def test_destructive_push_to_a_personal_branch_is_blocked(person: str) -> None:
    # ADR-0013: a personal branch is the trunk of that person's stacks.
    assert _refusal(f"{PUSH} --force origin {person}")
    assert _refusal(f"{PUSH} origin --delete {person}")
    assert _refusal(f"{PUSH} -f", branch=person)


def test_unknown_current_branch_fails_closed_for_an_implicit_force_push() -> None:
    assert guard.refusal(f"{PUSH} --force", current_branch=lambda _cwd: None, pr_base=lambda _a: "dev")


ALLOWED = [
    f"{PUSH} --force origin feat/main-menu",
    f"{PUSH} -fu origin feat/x",
    f"{PUSH} origin +HEAD:feat/main",
    f"{PUSH} origin main",  # not destructive; branch protection owns plain pushes
    f"{PUSH} -u origin feat/agentic-review-10-harness",
    f"{PUSH} origin :feat/old",
    "git commit -m 'note: " + PUSH + " --force to main'",
    "git commit -m \"$(cat <<'EOF'\nfix: never " + PUSH + ' -f origin main\nEOF\n)"',
    "cat <<EOF > notes.txt\n" + PUSH + " --force origin main\nEOF",
    "git log --oneline main",
    "gh pr view 12 --json mergeable",
    "gh api repos/o/r/pulls/12/merge",  # GET: is it merged?
    "ls -la",
    "bash scripts/setup-worktree.sh --web",
    "python3 - <<'EOF'\nprint('hello')\nEOF",
    "echo hi | bash",
    "python3 -c 'print(1)'",
    "if true; then echo ok; fi",
    f"{{ {PUSH} -f origin feat/x; }}",
    f"{PUSH} --repo=origin --force feat/main-menu",
]


@pytest.mark.parametrize("command", ALLOWED)
def test_safe_commands_pass(command: str) -> None:
    assert _refusal(command) is None, command


# --- merges ------------------------------------------------------------------------


# `gh pr merge` as written directly and behind gh's global flags.
GH_PR_MERGES = ["gh pr merge 3226 --merge", "gh -R o/r pr merge 3226 --merge"]


def test_gh_pr_merge_into_main_is_blocked_and_into_dev_is_left_to_the_ask_rule() -> None:
    for command in GH_PR_MERGES:
        assert _refusal(command, base="main"), command
        assert _refusal(command, base="dev") is None, command


def test_gh_pr_merge_with_an_unresolvable_base_fails_closed() -> None:
    assert _refusal("gh pr merge 3226 --merge", base=None)


# `gh stack merge` lands every layer up to the chosen PR in the stack's trunk (ADR-0010).
STACK_MERGES = [
    "gh stack merge",
    "gh stack merge 42 --squash",
    "gh stack merge --yes --rebase",
    "gh -R o/r stack merge 42",
    "gs merge",
    "cd web && gh stack merge 3",
]


@pytest.mark.parametrize("command", STACK_MERGES)
def test_gh_stack_merge_is_always_blocked(command: str) -> None:
    assert _refusal(command, base="dev"), command


@pytest.mark.parametrize(
    "command", ["gh stack view", "gh stack submit --open", "gh stack sync", "gh stack rebase --upstack"]
)
def test_other_gh_stack_commands_pass(command: str) -> None:
    assert _refusal(command) is None, command


API_MERGES = [
    "gh api -X PUT repos/o/r/pulls/12/merge -f merge_method=merge",
    "gh api --method PUT repos/o/r/pulls/12/merge-async",
    "gh api repos/o/r/pulls/12/merge -f sha=abc",
    "gh api graphql -f query='mutation { mergePullRequest(input: {pullRequestId: \"x\"}) { clientMutationId } }'",
    "gh api -X POST repos/o/r/merges -f base=main -f head=dev",
]


@pytest.mark.parametrize("command", API_MERGES)
def test_rest_and_graphql_merges_that_bypass_gh_pr_merge_are_blocked(command: str) -> None:
    assert _refusal(command), command


MUTATION = 'mutation { mergePullRequest(input: {pullRequestId: "x"}) { clientMutationId } }'


@pytest.mark.parametrize("flag", ["--input", "-F query=@"])
def test_graphql_merge_mutation_in_a_payload_file_is_blocked(tmp_path: Path, flag: str) -> None:
    payload = tmp_path / "payload.json"
    payload.write_text(json.dumps({"query": MUTATION}) if flag == "--input" else MUTATION, encoding="utf-8")
    sep = " " if flag == "--input" else ""
    assert _refusal(f"gh api graphql {flag}{sep}{payload}"), flag
    harmless = tmp_path / "read.json"
    harmless.write_text(json.dumps({"query": "query { viewer { login } }"}), encoding="utf-8")
    assert _refusal(f"gh api graphql {flag}{sep}{harmless}") is None, flag


@pytest.mark.parametrize(
    "command",
    [
        "gh api graphql --input -",
        "cat p.json | gh api graphql --input -",
        "gh api graphql --input /nonexistent/payload.json",
        "gh api graphql -F query=@-",
    ],
)
def test_graphql_payload_that_cannot_be_read_fails_closed(command: str) -> None:
    assert _refusal(command), command


def test_branch_merge_api_into_a_feature_branch_is_left_to_the_ask_rule() -> None:
    assert _refusal("gh api -X POST repos/o/r/merges -f base=feat/x -f head=dev") is None


def test_branch_merge_api_base_in_a_payload_file_is_checked(tmp_path: Path) -> None:
    into_main = tmp_path / "main.json"
    into_main.write_text(json.dumps({"base": "main", "head": "dev"}), encoding="utf-8")
    into_feat = tmp_path / "feat.json"
    into_feat.write_text(json.dumps({"base": "feat/x", "head": "dev"}), encoding="utf-8")
    base_file = tmp_path / "base.txt"
    base_file.write_text("refs/heads/master\n", encoding="utf-8")
    assert _refusal(f"gh api -X POST repos/o/r/merges --input {into_main}")
    assert _refusal(f"gh api repos/o/r/merges --input={into_main}")
    assert _refusal(f"gh api repos/o/r/merges -F base=@{base_file} -f head=dev")
    assert _refusal("gh api repos/o/r/merges --field=base=main -f head=dev")
    assert _refusal("gh api repos/o/r/merges -fbase=main -fhead=dev")
    assert _refusal(f"gh api repos/o/r/pulls/12/merge --input={into_feat}")
    assert _refusal(f"gh api -X POST repos/o/r/merges --input {into_feat}") is None


@pytest.mark.parametrize(
    "command",
    [
        "gh api -X POST repos/o/r/merges --input -",
        "echo '{}' | gh api repos/o/r/merges --input -",
        "gh api -X POST repos/o/r/merges --input /nonexistent/payload.json",
        "gh api repos/o/r/merges -F base=@- -f head=dev",
    ],
)
def test_branch_merge_api_payload_that_cannot_be_read_fails_closed(command: str) -> None:
    assert _refusal(command), command


# --- as Claude Code runs it -----------------------------------------------------------


def _run_hook(script: Path, payload: object, cwd: Path | None = None) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(script)],
        input=payload if isinstance(payload, str) else json.dumps(payload),
        text=True,
        capture_output=True,
        cwd=cwd,
        check=False,
        timeout=60,
    )


@pytest.mark.skipif(shutil.which("git") is None, reason="git is required")
def test_hook_process_blocks_with_exit_2_using_the_real_current_branch(tmp_path: Path) -> None:
    subprocess.run(["git", "init", "-q", "-b", "main", str(tmp_path)], check=True)
    payload = {"cwd": str(tmp_path), "tool_input": {"command": f"{PUSH} --force"}}
    blocked = _run_hook(GUARD, payload)
    assert blocked.returncode == 2, blocked
    assert "main" in blocked.stderr

    subprocess.run(["git", "-C", str(tmp_path), "checkout", "-q", "-b", "feat/main-menu"], check=True)
    assert _run_hook(GUARD, payload).returncode == 0


def test_hook_process_passes_ordinary_commands_and_fails_closed_on_garbage() -> None:
    assert _run_hook(GUARD, {"tool_input": {"command": "ls"}}).returncode == 0
    assert _run_hook(GUARD, "not json " + PUSH).returncode == 2
    assert _run_hook(GUARD, "not json").returncode == 0


def test_unparseable_push_fails_closed() -> None:
    assert _refusal(f"{PUSH} origin 'unterminated") is not None


def test_settings_wire_both_hooks_and_ask_for_merges() -> None:
    settings = json.loads(SETTINGS.read_text(encoding="utf-8"))
    pre = json.dumps(settings["hooks"]["PreToolUse"])
    post = json.dumps(settings["hooks"]["PostToolUse"])
    assert ".agents/hooks/bash_guard.py" in pre
    assert ".agents/hooks/ruff_on_edit.py" in post
    assert ".agents/hooks/field_guide.py" in json.dumps(settings["hooks"]["SessionStart"])
    ask = settings["permissions"]["ask"]
    assert "Bash(gh pr merge *)" in ask
    assert "Bash(gh api */merge*)" in ask
    assert "Bash(gh stack merge*)" in ask
    assert "Bash(gh * stack merge *)" in ask


# --- PostToolUse ruff hook --------------------------------------------------------------


@pytest.mark.skipif(shutil.which("uv") is None, reason="uv is required")
def test_ruff_hook_keeps_a_freshly_added_import_and_reports_it(tmp_path: Path) -> None:
    target = REPO_ROOT / "scripts" / f"zz_ruff_hook_probe_{tmp_path.name}.py"
    target.write_text('"""Probe."""\n\nimport json\nx  =  1\n', encoding="utf-8")
    try:
        result = _run_hook(RUFF_HOOK, {"tool_input": {"file_path": str(target)}}, cwd=REPO_ROOT)
        text = target.read_text(encoding="utf-8")
        assert "import json" in text, "ruff --fix deleted an import the next edit was about to use"
        assert "x = 1" in text, "ruff format did not run"
        assert result.returncode == 2, result
        assert "F401" in result.stderr
    finally:
        target.unlink(missing_ok=True)


def test_ruff_hook_ignores_non_python_files() -> None:
    assert _run_hook(RUFF_HOOK, {"tool_input": {"file_path": "README.md"}}).returncode == 0


def test_guard_crash_fails_closed_only_for_push_or_merge(monkeypatch: pytest.MonkeyPatch) -> None:
    """Exit 1 from a crashed hook lets the command run, so a crash must still exit 2 on a push."""
    import io

    def boom(*_a, **_k):
        raise RuntimeError("bug")

    monkeypatch.setattr(guard, "refusal", boom)
    for command, expected in ((f"{PUSH} origin feat/x", 2), ("ls", 0)):
        monkeypatch.setattr(sys, "stdin", io.StringIO(json.dumps({"tool_input": {"command": command}})))
        assert guard.main() == expected, command


@pytest.mark.skipif(not Path("/usr/bin/python3").exists(), reason="no system python3")
def test_guard_runs_under_the_system_python3() -> None:
    """The hook command is a bare `python3`; on macOS that can be the stock 3.9."""
    payload = json.dumps({"tool_input": {"command": f"{PUSH} -fu origin main"}})
    result = subprocess.run(
        ["/usr/bin/python3", str(GUARD)], input=payload, text=True, capture_output=True, check=False, timeout=60
    )
    assert result.returncode == 2, result.stderr


def test_bash_guard_and_pr_sh_agree_on_the_personal_branches() -> None:
    text = (HOOKS.parents[0] / "scripts" / "pr.sh").read_text(encoding="utf-8")
    default = text.split("PR_SH_PERSONAL_BRANCHES:-", 1)[1].split("}", 1)[0]
    assert tuple(default.split()) == guard.PERSONAL
