#!/usr/bin/env python3
"""SessionStart hook: put the team's field guide in front of every new agent session.

Cursor's swarm experiments found that a short, agent-maintained notes file injected at the
start of every agent ("Field Guide") kept many agents consistent. Ours is
``docs/field-guide/index.md``; this hook prints it as ``additionalContext`` in the JSON
shape Claude Code expects (Devin CLI reads the same hooks from ``.claude/settings.json``).

Never blocks a session: a missing or unreadable file prints nothing and exits 0.

Stdlib only; runs under any ``python3``.
"""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path
from typing import Optional

GUIDE = Path("docs") / "field-guide" / "index.md"


def project_dir() -> Path:
    env = os.environ.get("CLAUDE_PROJECT_DIR")
    return Path(env) if env else Path(__file__).resolve().parents[2]


def context(root: Path) -> Optional[str]:
    try:
        text = (root / GUIDE).read_text(encoding="utf-8").strip()
    except OSError:
        return None
    return text or None


def main(root: Optional[Path] = None) -> int:
    text = context(root or project_dir())
    if text is None:
        return 0
    payload = {"hookSpecificOutput": {"hookEventName": "SessionStart", "additionalContext": text}}
    sys.stdout.write(json.dumps(payload))
    return 0


if __name__ == "__main__":
    sys.exit(main())
