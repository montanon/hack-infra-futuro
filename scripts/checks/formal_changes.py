"""Which formal CI jobs a change needs, as GitHub step outputs (``lean=true``, ``tla=false``).

The Lean proofs and the TLC model checks are slow and only depend on their own inputs, so a pull
request runs each one only when it touches those inputs; a push to dev or main runs both
(``--all``). This is not a looser gate: a change to anything a job checks still runs it.

Usage: ``git diff --name-only BASE...HEAD | python3 scripts/checks/formal_changes.py`` or
``python3 scripts/checks/formal_changes.py --all``. Standard library only: CI runs it before
installing anything.
"""

import re
import sys

WORKFLOW = r"\.github/workflows/ci\.yml$"
INPUTS = {
    # ADR-0018: the kernel's sources, its generator and the generated file the drift check compares.
    "lean": [
        r"formal/",
        r"scripts/gen_fsm\.py$",
        r"apps/platform/api/platform_api/services/seia_fsm_gen\.py$",
        r"Makefile$",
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


def main(argv: list[str]) -> int:
    if argv == ["--all"]:
        result = dict.fromkeys(INPUTS, True)
    else:
        paths = argv or [line.strip() for line in sys.stdin if line.strip()]
        result = needed(paths)
    for job, run in result.items():
        print(f"{job}={'true' if run else 'false'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
