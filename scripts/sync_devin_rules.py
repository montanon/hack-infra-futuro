"""Generate Devin CLI's path-scoped rules from the shared ``.agents/rules/``.

Devin CLI does not read ``.agents/rules/`` and does not understand the ``paths:``
frontmatter the Claude Code adapter uses: a rule file without a recognized trigger is
``manual`` (never auto-applies). Devin's own ``.devin/rules/*.md`` wants
``trigger: glob`` plus a ``globs:`` list, so these copies are generated — same body,
frontmatter translated.

    uv run python -m scripts.sync_devin_rules           write .devin/rules/   (make sync-agents)
    uv run python -m scripts.sync_devin_rules --check   fail if they are stale (make contracts)
"""

import argparse
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / ".agents" / "rules"
TARGET = ROOT / ".devin" / "rules"
FRONTMATTER = re.compile(r"\A---\n(.*?)\n---\n", re.DOTALL)
PATH_ITEM = re.compile(r'^\s*-\s*["\']?(.+?)["\']?\s*$')


class SyncError(Exception):
    """A source rule file that cannot be translated; the message says why."""


def _paths(frontmatter: str, name: str) -> list[str]:
    lines = frontmatter.splitlines()
    if not lines or lines[0].strip() != "paths:":
        raise SyncError(f"{name}: first frontmatter key must be `paths:`")
    globs = [m.group(1) for line in lines[1:] if (m := PATH_ITEM.match(line))]
    if not globs:
        raise SyncError(f"{name}: `paths:` has no glob entries")
    return globs


def render(source: Path) -> str:
    text = source.read_text(encoding="utf-8")
    match = FRONTMATTER.match(text)
    if not match:
        raise SyncError(f"{source.name}: missing --- frontmatter ---")
    globs = _paths(match.group(1), source.name)
    header = "---\ntrigger: glob\nglobs:\n" + "".join(f'  - "{g}"\n' for g in globs) + "---\n"
    note = f"<!-- Generated from .agents/rules/{source.name} by `make sync-agents`. Edit the source. -->\n"
    return header + note + text[match.end() :]


def expected(source_dir: Path = SOURCE) -> dict[str, str]:
    return {p.name: render(p) for p in sorted(source_dir.glob("*.md"))}


def stale(source_dir: Path = SOURCE, target_dir: Path = TARGET) -> list[str]:
    want = expected(source_dir)
    have = {p.name for p in target_dir.glob("*.md")} if target_dir.is_dir() else set()
    problems = [f"{name}: missing" for name in sorted(want.keys() - have)]
    problems += [f"{name}: no source in .agents/rules/" for name in sorted(have - want.keys())]
    problems += [
        f"{name}: out of date"
        for name in sorted(want.keys() & have)
        if (target_dir / name).read_text(encoding="utf-8") != want[name]
    ]
    return problems


def write(source_dir: Path = SOURCE, target_dir: Path = TARGET) -> list[str]:
    want = expected(source_dir)
    target_dir.mkdir(parents=True, exist_ok=True)
    for path in target_dir.glob("*.md"):
        if path.name not in want:
            path.unlink()
    for name, text in want.items():
        (target_dir / name).write_text(text, encoding="utf-8")
    return sorted(want)


def main(argv: list[str] | None = None, source_dir: Path = SOURCE, target_dir: Path = TARGET) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0] if __doc__ else None)
    parser.add_argument("--check", action="store_true", help="fail if .devin/rules is stale")
    args = parser.parse_args(argv)
    try:
        if args.check:
            problems = stale(source_dir, target_dir)
            for p in problems:
                print(f"sync-devin-rules: .devin/rules/{p}; run `make sync-agents`")
            if not problems:
                print("sync-devin-rules: .devin/rules is current")
            return 1 if problems else 0
        for name in write(source_dir, target_dir):
            print(f"sync-devin-rules: wrote .devin/rules/{name}")
    except SyncError as exc:
        print(f"sync-devin-rules: {exc}")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
