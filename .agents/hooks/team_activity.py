#!/usr/bin/env python3
"""Who is working on what: the team's open PRs, grouped by person (ADR-0014).

Every agent opens a draft PR as soon as it has a first commit, so the open PRs are the
public record of work in flight. This script groups them by lane: a PR belongs to the
person whose branch (``ricky``, ``seba``, ``alonso``) its stack sits on; ``<person> -> dev``
and ``dev -> main`` PRs are releases.

Two modes:
- ``python3 .agents/hooks/team_activity.py`` (or ``make who``) prints the list.
- ``--hook``: the SessionStart hook; prints it as ``additionalContext`` so every new session
  knows what the others are doing before it picks work.

Never blocks a session: without ``gh``, offline or slow, it prints nothing and exits 0.

Stdlib only; runs under any ``python3``.
"""

from __future__ import annotations

import json
import subprocess
import sys
from collections.abc import Mapping, Sequence
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional

sys.path.insert(0, str(Path(__file__).resolve().parent))
from bash_guard import PERSONAL

TRUNKS = ("dev", "main")
FIELDS = "number,title,headRefName,baseRefName,isDraft,author,updatedAt,url"
GH_TIMEOUT = 8

# A PR as `gh pr list --json` returns it; values are str, bool or a nested author object.
PR = Mapping[str, Any]


def lane(pr: PR, by_head: Mapping[str, PR]) -> str:
    """The person whose branch this PR's stack sits on, ``releases``, or ``other``."""
    if pr["headRefName"] in PERSONAL or pr["headRefName"] in TRUNKS:
        return "releases"
    base, seen = pr["baseRefName"], set()
    while base not in PERSONAL and base not in TRUNKS and base in by_head and base not in seen:
        seen.add(base)
        base = by_head[base]["baseRefName"]
    return base if base in PERSONAL else "other"


def ago(stamp: str, now: datetime) -> str:
    # macOS /usr/bin/python3 is 3.9: fromisoformat does not take a trailing Z there.
    start = datetime.fromisoformat(stamp.replace("Z", "+00:00"))  # noqa: FURB162 (Python 3.9)
    minutes = int((now - start).total_seconds() // 60)
    if minutes < 60:
        return f"{max(minutes, 0)}m ago"
    return f"{minutes // 60}h ago" if minutes < 48 * 60 else f"{minutes // 1440}d ago"


def render(prs: Sequence[PR], now: datetime) -> str:
    by_head = {p["headRefName"]: p for p in prs}
    groups: dict[str, list[PR]] = {}
    for pr in sorted(prs, key=lambda p: p["updatedAt"], reverse=True):
        groups.setdefault(lane(pr, by_head), []).append(pr)
    lines = ["# Team activity: open PRs by person (ADR-0014)", ""]
    if not prs:
        lines.append("No open PRs: nobody has work in flight. Claim an issue and open a draft PR.")
    for name in (*PERSONAL, "releases", "other"):
        if name not in groups:
            continue
        lines.append(f"## {name}")
        for pr in groups[name]:
            state = "draft" if pr["isDraft"] else "ready for review"
            route = f"{pr['headRefName']} -> {pr['baseRefName']}"
            lines.append(f"- #{pr['number']} {pr['title']} ({state}; {route}; {ago(pr['updatedAt'], now)})")
        lines.append("")
    lines.append("Before picking work, make sure nobody above already has it.")
    return "\n".join(lines).rstrip() + "\n"


def open_prs() -> Optional[list[PR]]:
    try:
        out = subprocess.run(
            ["gh", "pr", "list", "--state", "open", "--limit", "100", "--json", FIELDS],
            capture_output=True,
            text=True,
            timeout=GH_TIMEOUT,
            check=True,
        ).stdout
        prs = json.loads(out)
    except (OSError, subprocess.SubprocessError, ValueError):
        return None
    return prs if isinstance(prs, list) else None


def main(argv: Sequence[str] = (), prs: Optional[list[PR]] = None, now: Optional[datetime] = None) -> int:
    prs = open_prs() if prs is None else prs
    if prs is None:
        if "--hook" not in argv:
            print("team activity: could not list PRs (is gh installed and signed in?)", file=sys.stderr)
        return 0
    try:
        text = render(prs, now or datetime.now(timezone.utc))  # noqa: UP017 (datetime.UTC is 3.11+)
    except (KeyError, TypeError, ValueError, AttributeError):
        # Malformed gh output must never break a session; the hook stays silent.
        if "--hook" not in argv:
            print("team activity: unexpected PR data from gh", file=sys.stderr)
        return 0
    if "--hook" in argv:
        payload = {"hookSpecificOutput": {"hookEventName": "SessionStart", "additionalContext": text}}
        sys.stdout.write(json.dumps(payload))
    else:
        sys.stdout.write(text)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
