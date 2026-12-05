#!/usr/bin/env python3
"""PostToolUse(Edit|Write) hook: format the edited Python file and report its lint, never delete code.

``ruff check --fix`` on every edit removed imports an edit had just added (F401) and assignments
the next edit was about to read (F841): the edit lands one step at a time, the fixer sees the
half-written state. So the safe fixes still apply, those two are marked unfixable, and whatever
remains is printed for the edited files only.

Two runtimes call this one script; only the payload and the reporting channel differ:

- Claude Code sends ``tool_input.file_path``. Exit 2 on PostToolUse does not undo or block the
  edit (it already ran); it is the code that shows stderr to Claude. Devin CLI sends the same
  field from its ``write`` and ``edit`` tools (``.devin/hooks.v1.json``).
- Codex (``--codex``) sends ``apply_patch`` with the patch text in ``tool_input.command`` and no
  file path, so the edited files are read from the patch's ``Add File`` / ``Update File`` /
  ``Move to`` headers, relative to the payload ``cwd``. Exit 2 there turns the already-applied
  patch into a failed tool call for the model, so lint is reported as ``additionalContext`` JSON
  on stdout with exit 0 instead.

Exit 0 otherwise, including when ruff/uv is unavailable: a missing tool must not turn every edit
into an error.

``uv run --no-sync`` uses the edited tree's environment as it is; it never re-resolves or
re-installs dependencies on an edit. The file's own directory is the cwd, so a worktree uses its
own project config.
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

MAX_LINES = 20
UNFIXABLE = "F401,F841"
# apply_patch headers that name a file present after the patch (a Delete File leaves none).
_PATCH_HEADERS = ("*** Add File: ", "*** Update File: ", "*** Move to: ")


def _ruff(args: list[str], cwd: Path) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["uv", "run", "--no-sync", "ruff", *args],
        cwd=cwd,
        capture_output=True,
        text=True,
        timeout=30,
        check=False,
    )


def patch_paths(patch: str, cwd: str | None) -> list[Path]:
    """The files an ``apply_patch`` patch leaves behind, resolved against ``cwd``."""
    out: list[Path] = []
    for line in patch.splitlines():
        for header in _PATCH_HEADERS:
            if line.startswith(header):
                path = Path(line[len(header) :].strip())
                path = path if path.is_absolute() or not cwd else Path(cwd) / path
                if path not in out:
                    out.append(path)
    return out


def edited_paths(data: object, codex: bool) -> list[Path]:
    if not isinstance(data, dict):
        return []
    tool_input = data.get("tool_input") or {}
    if not isinstance(tool_input, dict):
        return []
    if codex:
        patch, cwd = tool_input.get("command"), data.get("cwd")
        return patch_paths(patch, cwd if isinstance(cwd, str) else None) if isinstance(patch, str) else []
    raw = tool_input.get("file_path")
    return [Path(raw)] if isinstance(raw, str) and raw else []


def lint_report(path: Path) -> str | None:
    """Format ``path``, apply the safe fixes, and return what remains (None when clean or skipped)."""
    if path.suffix != ".py" or not path.is_file():
        return None
    try:
        _ruff(["format", "--quiet", str(path)], path.parent)
        check = _ruff(
            ["check", "--fix", "--unfixable", UNFIXABLE, "--output-format", "concise", "--quiet", str(path)],
            path.parent,
        )
    except (OSError, subprocess.SubprocessError):
        return None
    if check.returncode != 1:  # 0 = clean; 2 = ruff itself failed (config, missing binary)
        return None
    lines = [ln for ln in check.stdout.splitlines() if ln.strip()]
    more = f"\n... {len(lines) - MAX_LINES} more" if len(lines) > MAX_LINES else ""
    return f"ruff: {len(lines)} remaining in {path.name}\n" + "\n".join(lines[:MAX_LINES]) + more


def main(argv: list[str]) -> int:
    codex = "--codex" in argv
    try:
        data = json.load(sys.stdin)
    except json.JSONDecodeError:
        return 0
    reports = [r for r in (lint_report(p) for p in edited_paths(data, codex)) if r]
    if not reports:
        return 0
    text = "\n".join(reports)
    if codex:
        print(json.dumps({"hookSpecificOutput": {"hookEventName": "PostToolUse", "additionalContext": text}}))
        return 0
    print(text, file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
