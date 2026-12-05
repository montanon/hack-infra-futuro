"""The field guide stays short enough to inject into every agent session, and its paths exist.

``docs/field-guide/index.md`` is read at the start of every session (``AGENTS.md`` §1, the
``SessionStart`` hook, Kiro steering). A long file costs every agent context on every start,
so it is capped; backticked repository paths in it must exist so no agent is sent somewhere
that is gone.
"""

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
GUIDE = ROOT / "docs" / "field-guide" / "index.md"
MAX_LINES = 60
PATH = re.compile(r"`((?:\.agents|\.claude|\.kiro|app|web|tests|scripts|specs|docs|alembic)/[^`\s*<>]*)`")


def check(guide: Path = GUIDE, root: Path = ROOT) -> list[str]:
    if not guide.is_file():
        return [f"{guide.relative_to(root)} is missing"]
    text = guide.read_text(encoding="utf-8")
    errors = []
    lines = len(text.splitlines())
    if lines > MAX_LINES:
        errors.append(f"{lines} lines (max {MAX_LINES}); move detail into the corpus or a skill")
    errors.extend(f"path `{p}` does not exist" for p in PATH.findall(text) if not (root / p.rstrip("/.,")).exists())
    return errors


def main(guide: Path = GUIDE, root: Path = ROOT) -> int:
    errors = check(guide, root)
    for e in errors:
        print(f"field-guide: {e}")
    if not errors:
        print("field-guide: ok")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
