"""(Re)create the Claude Code adapter links into .agents/ on any OS.

``.claude/skills``, ``.claude/rules`` and ``.claude/agents`` point at the same folders in ``.agents/``,
and ``.kiro/skills`` at ``.agents/skills`` (Kiro's IDE reads skills only there), so every
agent tool shares one copy. Git stores them as symlinks. On Windows without symlink support
(``core.symlinks=false`` or no Developer Mode), git checks them out as small text files holding
the target path; this script replaces those with **directory junctions**, which need no special
rights, and tells git to ignore the change in the working tree.

Idempotent. Refuses to replace a real directory that has content.

    uv run python -m scripts.link_agents        (also run by `make setup`)
"""

import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LINKS = ("skills", "rules", "agents")
KIRO_LINKS = ("skills",)


class LinkError(Exception):
    """A link that cannot be created safely; the message says why."""


def _points_to(link: Path, target: Path) -> bool:
    try:
        return link.exists() and link.resolve() == target.resolve()
    except OSError:
        return False


def _junction(link: Path, target: Path) -> None:
    """Create a Windows directory junction (no admin or Developer Mode needed)."""
    subprocess.run(["cmd", "/c", "mklink", "/J", str(link), str(target)], check=True, capture_output=True)


def _clear(link: Path, expected: str) -> None:
    """Remove what stands where the link should be, if it is safe to."""
    if link.is_symlink() or (hasattr(link, "is_junction") and link.is_junction()):
        link.unlink()
    elif link.is_file():
        # A symlink checked out as a text file holds just the target path.
        if link.read_text(encoding="utf-8", errors="replace").strip() != expected:
            raise LinkError(f"{link} is a file that is not a checked-out link; move it away first")
        link.unlink()
    elif link.is_dir():
        if any(link.iterdir()):
            raise LinkError(f"{link} is a real directory with content; move it into .agents/ first")
        link.rmdir()


def ensure_link(root: Path, name: str, *, windows: bool | None = None, tool: str = ".claude") -> str:
    """Make ``root/<tool>/<name>`` point at ``root/.agents/<name>``. Returns what was done."""
    windows = os.name == "nt" if windows is None else windows
    link, target = root / tool / name, root / ".agents" / name
    if not target.is_dir():
        raise LinkError(f"{target} does not exist")
    if _points_to(link, target):
        return f"{tool}/{name}: ok"
    expected = f"../.agents/{name}"
    _clear(link, expected)
    link.parent.mkdir(exist_ok=True)
    try:
        link.symlink_to(expected, target_is_directory=True)
    except OSError as exc:
        if not windows:
            raise LinkError(f"cannot create the symlink {tool}/{name}: {exc}") from exc
        _junction(link, target)
        subprocess.run(
            ["git", "update-index", "--skip-worktree", f"{tool}/{name}"], cwd=root, check=False, capture_output=True
        )
        return f"{tool}/{name}: junction created (symlinks unavailable)"
    return f"{tool}/{name}: symlink created"


def main(root: Path = ROOT) -> int:
    try:
        for name in LINKS:
            print(f"link-agents: {ensure_link(root, name)}")
        for name in KIRO_LINKS:
            print(f"link-agents: {ensure_link(root, name, tool='.kiro')}")
    except LinkError as exc:
        print(f"link-agents: {exc}")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
