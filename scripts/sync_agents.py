"""Generate Kiro's copies of the shared subagents from ``.agents/agents/``.

Claude Code (through the ``.claude/agents`` link) and Devin CLI read ``.agents/agents/*.md``
as they are. Kiro reads ``.kiro/agents/`` and wants its own model ids, and an unknown id makes
the first prompt fail, so its copies are generated: same name, description and prompt, the
model alias translated, Claude Code's ``tools`` list dropped (Kiro names tools differently),
and the shared skills attached as resources.

    uv run python -m scripts.sync_agents           write .kiro/agents/   (make sync-agents)
    uv run python -m scripts.sync_agents --check   fail if they are stale (make contracts)
"""

import argparse
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / ".agents" / "agents"
TARGET = ROOT / ".kiro" / "agents"
FRONTMATTER = re.compile(r"\A---\n(.*?)\n---\n", re.DOTALL)
# Kiro model ids. Confirm with `/model` in Kiro when its catalogue changes.
KIRO_MODELS = {"opus": "claude-opus-5.5", "sonnet": "claude-sonnet-5.5", "haiku": "claude-haiku-5.5"}
DROPPED = {"tools"}
RESOURCES = (
    "resources:\n  - skill://.agents/skills/*/SKILL.md\n  - file://AGENTS.md\n  - file://docs/field-guide/index.md"
)


class SyncError(Exception):
    """A source agent file that cannot be translated; the message says why."""


def render(source: Path) -> str:
    text = source.read_text(encoding="utf-8")
    match = FRONTMATTER.match(text)
    if not match:
        raise SyncError(f"{source.name}: missing --- frontmatter ---")
    lines = []
    for line in match.group(1).splitlines():
        key, _, value = line.partition(":")
        key, value = key.strip(), value.strip()
        if key in DROPPED:
            continue
        if key == "model":
            if value not in KIRO_MODELS:
                raise SyncError(f"{source.name}: model '{value}' has no Kiro id in scripts/sync_agents.py")
            lines.append(f"model: {KIRO_MODELS[value]}")
        else:
            lines.append(line)
    body = text[match.end() :]
    note = f"<!-- Generated from .agents/agents/{source.name} by `make sync-agents`. Edit the source. -->\n"
    return "---\n" + "\n".join(lines) + "\n" + RESOURCES + "\n---\n" + note + body


def expected(source_dir: Path = SOURCE) -> dict[str, str]:
    return {p.name: render(p) for p in sorted(source_dir.glob("*.md"))}


def stale(source_dir: Path = SOURCE, target_dir: Path = TARGET) -> list[str]:
    want = expected(source_dir)
    have = {p.name for p in target_dir.glob("*.md")} if target_dir.is_dir() else set()
    problems = [f"{name}: missing" for name in sorted(want.keys() - have)]
    problems += [f"{name}: no source in .agents/agents/" for name in sorted(have - want.keys())]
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
    parser.add_argument("--check", action="store_true", help="fail if .kiro/agents is stale")
    args = parser.parse_args(argv)
    try:
        if args.check:
            problems = stale(source_dir, target_dir)
            for p in problems:
                print(f"sync-agents: .kiro/agents/{p}; run `make sync-agents`")
            if not problems:
                print("sync-agents: .kiro/agents is current")
            return 1 if problems else 0
        for name in write(source_dir, target_dir):
            print(f"sync-agents: wrote .kiro/agents/{name}")
    except SyncError as exc:
        print(f"sync-agents: {exc}")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
