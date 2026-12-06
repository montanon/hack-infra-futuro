"""Where downloads land: file names, the "already there" test, and writes that never leave a
truncated file behind (a later run would skip it as complete)."""

import re
from pathlib import Path


def slug(name: str) -> str:
    return re.sub(r"[^A-Za-z0-9_-]+", "_", name).strip("_")


def exists(path: Path) -> bool:
    """True when a previous run finished this file. Writes are atomic, so any file is whole."""
    return path.is_file() and path.stat().st_size > 0


def write_atomic(path: Path, data: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    partial = path.with_name(path.name + ".part")
    partial.write_bytes(data)
    partial.replace(path)
