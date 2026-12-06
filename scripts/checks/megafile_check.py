"""No source file grows past a line limit unless it is allowlisted with a reason.

Cursor's agent swarms found that files everyone appends to ("megafiles") become the main
source of merge conflicts and cost. With several people's agents building in parallel the
same happens here, so a file over the limit fails ``make contracts`` and gets split instead.

The allowlist, ``scripts/checks/megafiles_allow.txt``, holds one ``path  # reason`` per line.
Generated files are skipped.
"""

import subprocess
import sys
from collections.abc import Iterable
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
ALLOWLIST = ROOT / "scripts" / "checks" / "megafiles_allow.txt"
LIMIT = 400
SCANNED = ("apps/", "packages/", "scripts/", "tests/", ".agents/hooks/")
SUFFIXES = {".py", ".ts", ".tsx", ".js", ".jsx", ".sh"}
# Generated, never hand-edited, and drift-checked in CI (ADR-0004, ADR-0018): their size follows the source.
GENERATED = {
    "apps/platform/web/src/api/schema.gen.ts",
    "apps/citizen/web/src/api/schema.gen.ts",
    "apps/platform/api/platform_api/services/seia_fsm_gen.py",
}


def read_allowlist(path: Path) -> tuple[set[str], list[str]]:
    """Return the allowlisted paths and the lines that lack a reason."""
    allowed: set[str] = set()
    errors: list[str] = []
    if not path.is_file():
        return allowed, errors
    for n, raw in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        entry, _, reason = line.partition("#")
        if not reason.strip():
            errors.append(f"{path.name}:{n}: '{entry.strip()}' needs a reason after '#'")
        allowed.add(entry.strip())
    return allowed, errors


def oversized(root: Path, files: Iterable[str], allowed: set[str], limit: int = LIMIT) -> list[str]:
    errors = []
    for rel in sorted(files):
        if rel in GENERATED or rel in allowed or Path(rel).suffix not in SUFFIXES:
            continue
        if not rel.startswith(SCANNED):
            continue
        path = root / rel
        if not path.is_file():
            continue
        lines = len(path.read_text(encoding="utf-8", errors="replace").splitlines())
        if lines > limit:
            errors.append(f"{rel}: {lines} lines (limit {limit}); split it into modules")
    return errors


def tracked_files(root: Path) -> list[str]:
    out = subprocess.run(["git", "ls-files"], cwd=root, check=True, capture_output=True, text=True).stdout
    return out.splitlines()


def main(root: Path = ROOT, allowlist: Path = ALLOWLIST) -> int:
    allowed, errors = read_allowlist(allowlist)
    errors += oversized(root, tracked_files(root), allowed)
    for e in errors:
        print(f"megafiles: {e}")
    if not errors:
        print(f"megafiles: no source file over {LIMIT} lines")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
