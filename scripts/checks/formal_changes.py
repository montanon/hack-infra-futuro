"""Which formal CI jobs a change needs, as GitHub step outputs (``lean=true``, ``tla=false``).

The Lean proofs and the TLC model checks are slow and only depend on their own inputs, so a pull
request runs each one only when it touches those inputs; a push to dev or main runs both
(``--all``). This is not a looser gate: a change to anything a job checks still runs it.

Usage: ``python3 scripts/checks/formal_changes.py --base SHA`` (diffs ``SHA...HEAD``) or
``--all``. It fails closed: if the diff fails or is empty, both jobs run. Standard library only:
CI runs it before installing anything.
"""

import re
import subprocess
import sys
from pathlib import Path

WORKFLOW = r"\.github/workflows/ci\.yml$"
INPUTS = {
    # ADR-0018: the kernel's sources, its generator and the generated file the drift check compares.
    "lean": [
        r"formal/",
        r"scripts/gen_fsm\.py$",
        r"apps/platform/api/platform_api/services/seia_fsm_gen\.py$",
        r"Makefile$",
        # gen_fsm.py ruff-formats its output, and the drift check compares it byte for byte.
        r"pyproject\.toml$",
        r"uv\.lock$",
        r"\.python-version$",
        WORKFLOW,
    ],
    # The TLA+ specs, their runner, and the replay of their behaviours through the kernel.
    "tla": [
        r"specs/",
        r"scripts/checks/tla_check\.sh$",
        r"scripts/tla_replay/",
        r"tests/kernel/",
        WORKFLOW,
    ],
}
PATTERNS = {job: re.compile("^(?:" + "|".join(rules) + ")") for job, rules in INPUTS.items()}


def needed(changed: list[str]) -> dict[str, bool]:
    return {job: any(pattern.match(path) for path in changed) for job, pattern in PATTERNS.items()}


def changed_since(base: str, cwd: Path | None = None) -> list[str]:
    """The paths changed from ``base`` to HEAD, or an empty list if git cannot tell."""
    diff = subprocess.run(
        ["git", "diff", "--name-only", f"{base}...HEAD"], cwd=cwd, capture_output=True, text=True, check=False
    )
    return diff.stdout.split() if diff.returncode == 0 else []


def main(argv: list[str], cwd: Path | None = None) -> int:
    if argv[:1] == ["--base"]:
        paths = changed_since(argv[1], cwd)
    elif argv == ["--all"]:
        paths = []
    else:
        paths = argv
    # An empty list means "unknown" (a push, a failed or empty diff): run everything.
    result = needed(paths) if paths else dict.fromkeys(INPUTS, True)
    for job, run in result.items():
        print(f"{job}={'true' if run else 'false'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
