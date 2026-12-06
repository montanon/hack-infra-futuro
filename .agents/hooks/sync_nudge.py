#!/usr/bin/env python3
"""Tell a session which of its branches fell behind, and how to catch up (ADR-0013).

After each ``<person> -> dev`` release, every personal branch must merge ``dev`` back in,
and work branches must pick up what landed on their person's branch. Agents that miss it
build on stale code and hit conflicts at release time. This script fetches, then checks:

- the person's branch (``git config hif.person``) against ``origin/dev``;
- the current work branch against ``origin/<person>``;
- the current branch against its upstream.

Two modes:
- ``python3 .agents/hooks/sync_nudge.py`` (or ``make sync-status``) prints what is behind.
- ``--hook``: the SessionStart hook; prints it as ``additionalContext`` for the agent and a
  ``systemMessage`` for the person, and prints nothing when everything is in sync.
``--no-fetch`` skips the fetch (tests, or offline).

Never blocks a session: outside a repository, offline or slow, it says nothing and exits 0.

Stdlib only; runs under any ``python3``.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import time
from collections.abc import Sequence
from pathlib import Path
from typing import Optional

sys.path.insert(0, str(Path(__file__).resolve().parent))
try:
    from bash_guard import PERSONAL
except Exception:  # a broken guard (say, mid-merge) must not break the session
    PERSONAL = ("ricky", "seba", "alonso", "trini")

TRUNKS = ("dev", "main")
FETCH_TIMEOUT = 8
GIT_TIMEOUT = 3
BUDGET = 15  # seconds for the whole run; the SessionStart hook's timeout is 20
_deadline: list[Optional[float]] = [None]  # set by _main at the start of a run; None: no run budget
# A fetch at session start must never ask for a password or a passphrase.
_FETCH_ENV = {
    **os.environ,
    "GIT_TERMINAL_PROMPT": "0",
    "GIT_SSH_COMMAND": os.environ.get("GIT_SSH_COMMAND", "ssh") + " -o BatchMode=yes",
}


def git(
    cwd: Optional[str], *args: str, timeout: float = GIT_TIMEOUT, env: Optional[dict[str, str]] = None
) -> Optional[str]:
    """``git`` output, or None on any failure or once the run's time budget is spent."""
    deadline = _deadline[0]
    left = timeout if deadline is None else min(timeout, deadline - time.monotonic())
    if left <= 0:
        return None
    try:
        out = subprocess.run(
            ["git", *args],
            cwd=cwd,
            env=env,
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
            timeout=left,
            check=True,
            start_new_session=True,  # no controlling terminal: nothing can prompt on the TUI
        )
    except (OSError, subprocess.SubprocessError):
        return None
    return out.stdout.strip()


def behind(cwd: Optional[str], ref: str, target: str) -> int:
    """How many commits ``target`` has that ``ref`` lacks; 0 when either is unknown."""
    out = git(cwd, "rev-list", "--count", f"{ref}..{target}")
    return int(out) if out and out.isdigit() else 0


def plural(n: int) -> str:
    return f"{n} commit" if n == 1 else f"{n} commits"


def exists(cwd: Optional[str], ref: str) -> bool:
    return git(cwd, "rev-parse", "--verify", "--quiet", f"{ref}^{{commit}}") is not None


def landed(cwd: Optional[str], personal: str) -> bool:
    """HEAD reached ``personal`` through a merge: an ancestor, but off its first-parent line.

    A branch freshly cut from ``personal`` is an ancestor too, but on its first-parent line.
    """
    if git(cwd, "merge-base", "--is-ancestor", "HEAD", personal) is None:
        return False
    head = git(cwd, "rev-parse", "HEAD")
    line = git(cwd, "rev-list", "--first-parent", personal)
    return bool(head) and line is not None and head not in line.split()


def nudges(cwd: Optional[str]) -> list[str]:
    """One line per branch that is behind, with the command that fixes it."""
    lines: list[str] = []
    person = git(cwd, "config", "hif.person") or ""
    if not person:
        lines.append(
            "`git config hif.person` is empty: ask the person whose branch this clone works on, "
            "then `git config hif.person <name>` (ADR-0013)."
        )
    personal = f"origin/{person}"
    has_personal = bool(person) and exists(cwd, personal) and exists(cwd, "origin/dev")
    if has_personal:
        n = behind(cwd, personal, "origin/dev")
        if n:
            if behind(cwd, "origin/dev", personal) == 0:
                fix = f"`git push origin origin/dev:{person}` (a fast-forward: `{person}` has nothing `dev` lacks)"
                if git(cwd, "symbolic-ref", "--short", "-q", "HEAD") == person:
                    fix = f"`git merge --ff-only origin/dev && git push` (`{person}` has nothing `dev` lacks)"
            else:
                fix = (
                    f"`bash .agents/scripts/pr.sh sync` on the open `{person} -> dev` release PR, or "
                    f"`git switch {person} && git pull --ff-only && git merge origin/dev && git push`"
                )
            lines.append(f"`{person}` is {plural(n)} behind `dev`. Sync it before new work: {fix}.")

    branch = git(cwd, "symbolic-ref", "--short", "-q", "HEAD")
    if not branch:
        return lines
    work = has_personal and branch not in PERSONAL and branch not in TRUNKS
    upstream = git(cwd, "rev-parse", "--abbrev-ref", "--symbolic-full-name", "@{upstream}")
    # A work branch cut from origin/<person> tracks it; the check below covers that case.
    if upstream and not (work and upstream == personal):
        n = behind(cwd, "HEAD", upstream)
        if n:
            lines.append(f"`{branch}` is {plural(n)} behind `{upstream}`: `git pull --ff-only` before editing.")
    if work:
        n = behind(cwd, "HEAD", personal)
        if n and landed(cwd, personal):
            lines.append(
                f"`{branch}` has already landed in `{person}`: start new work on a fresh branch from "
                f"`origin/{person}`, not here."
            )
        elif n:
            lines.append(
                f"`{branch}` is missing {plural(n)} from `{person}`: `git merge origin/{person}` "
                "(a stack layer: `gh stack rebase` instead)."
            )
    return lines


def render(lines: Sequence[str]) -> str:
    body = "\n".join(f"- {line}" for line in lines)
    return (
        "# Branches behind (ADR-0013)\n\n"
        f"{body}\n\n"
        "Tell the person, and sync before you branch or edit: stale branches conflict at release.\n"
    )


def main(argv: Sequence[str] = ()) -> int:
    try:
        return _main(argv)
    except Exception:  # a nudge is advice: no failure of its own may block a session
        return 0
    finally:
        _deadline[0] = None  # the budget belongs to this run; a later caller starts without one


def _main(argv: Sequence[str]) -> int:
    _deadline[0] = time.monotonic() + BUDGET
    if git(None, "rev-parse", "--is-inside-work-tree") != "true":
        return 0
    if "--no-fetch" not in argv:
        git(None, "fetch", "--quiet", "--prune", "origin", timeout=FETCH_TIMEOUT, env=_FETCH_ENV)
    lines = nudges(None)
    if "--hook" not in argv:
        sys.stdout.write(render(lines) if lines else "All branches are in sync with dev.\n")
        return 0
    if lines:
        payload = {
            "systemMessage": f"Sync needed: {lines[0]}" + (f" (+{len(lines) - 1} more)" if len(lines) > 1 else ""),
            "hookSpecificOutput": {"hookEventName": "SessionStart", "additionalContext": render(lines)},
        }
        sys.stdout.write(json.dumps(payload))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
