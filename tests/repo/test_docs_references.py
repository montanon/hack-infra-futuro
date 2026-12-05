"""The human and agent docs only reference make targets, skills and paths that exist.

README.md, ONBOARDING.md and AGENTS.md are the first things people and agents read; a command
or path that no longer exists there costs more than anywhere else.
"""

import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
DOCS = ["README.md", "ONBOARDING.md", "AGENTS.md"]
MAKE_TARGET = re.compile(r"`make ([a-z][a-z-]*)")
PATH = re.compile(r"`((?:\.agents|\.claude|\.codex|app|web|tests|scripts|specs|docs|alembic)/[^`\s*<>]*)`")
TABLE_SKILL = re.compile(r"^\|[^|\n]*\| `([a-z][a-z-]*)` \|", re.MULTILINE)


def _text(doc: str) -> str:
    return (ROOT / doc).read_text(encoding="utf-8")


def _skills() -> set[str]:
    return {p.parent.name for p in (ROOT / ".agents" / "skills").glob("*/SKILL.md")}


@pytest.mark.parametrize("doc", DOCS)
def test_make_targets_exist(doc: str) -> None:
    targets = set(re.findall(r"^([a-z][a-z-]*):", _text("Makefile"), re.MULTILINE))
    assert set(MAKE_TARGET.findall(_text(doc))) - targets == set()


@pytest.mark.parametrize("doc", DOCS)
def test_paths_exist(doc: str) -> None:
    missing = [p for p in PATH.findall(_text(doc)) if not (ROOT / p.rstrip("/.,")).exists()]
    assert missing == []


@pytest.mark.parametrize("doc", ["AGENTS.md", "ONBOARDING.md"])
def test_every_skill_is_mentioned(doc: str) -> None:
    text = _text(doc)
    assert {s for s in _skills() if f"`{s}`" not in text} == set()


def test_skill_table_in_agents_md_names_real_skills() -> None:
    assert set(TABLE_SKILL.findall(_text("AGENTS.md"))) - _skills() == set()
