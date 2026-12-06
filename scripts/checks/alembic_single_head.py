"""Fail unless the Alembic history has exactly one head.

Two heads means two branches each added a migration on the same parent: ``alembic upgrade head``
then refuses to run. The fix is ``uv run alembic merge heads -m "merge"`` (or rebasing one
migration's ``down_revision`` onto the other), never deleting a migration that already shipped.
"""

import sys
from pathlib import Path

from alembic.config import Config
from alembic.script import ScriptDirectory

ROOT = Path(__file__).resolve().parents[2]


def heads(ini: Path = ROOT / "alembic.ini") -> list[str]:
    config = Config(str(ini))
    config.set_main_option("script_location", str(ini.parent / "packages" / "db" / "migrations"))
    return list(ScriptDirectory.from_config(config).get_heads())


def main() -> int:
    found = heads()
    if len(found) == 1:
        print(f"alembic: single head {found[0]}")
        return 0
    print(f"alembic: expected 1 head, found {len(found)}: {', '.join(sorted(found)) or 'none'}")
    print('fix: uv run alembic merge heads -m "merge heads"')
    return 1


if __name__ == "__main__":
    sys.exit(main())
