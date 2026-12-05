"""Mermaid blocks in the repo's Markdown avoid what GitHub's renderer cannot parse.

GitHub showed "Unable to render rich display" for flowcharts that used `X` and `O` as node
ids: Mermaid reads `x` and `o` after a link as edge endings (`--x`, `--o`). Name nodes with a
word instead.
"""

import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
BLOCK = re.compile(r"```mermaid\n(.*?)```", re.DOTALL)
BAD_ID = re.compile(r"(?:^|\s|-->)\s*([xXoO])(?=[\[({>\s]|$)", re.MULTILINE)
# Labels ("..." and |...|) are text, not node ids: drop them before looking for ids.
LABEL = re.compile(r'"[^"]*"|\|[^|]*\|')
FILES = [p for p in ROOT.rglob("*.md") if not {"node_modules", ".venv", ".git", "data"} & set(p.parts)]


def _blocks() -> list[tuple[str, str]]:
    return [(p.relative_to(ROOT).as_posix(), b) for p in FILES for b in BLOCK.findall(p.read_text(encoding="utf-8"))]


def test_there_are_mermaid_blocks_to_check() -> None:
    assert _blocks()


@pytest.mark.parametrize(("path", "block"), _blocks())
def test_no_single_letter_x_or_o_node_ids(path: str, block: str) -> None:
    assert BAD_ID.findall(LABEL.sub(" ", block)) == [], f"{path}: rename nodes named x/o (GitHub cannot render them)"


def test_the_check_catches_the_case_that_broke() -> None:
    broken = 'B -->|No| X["Resolución"]\n    O -->|"4 días"| P'
    assert BAD_ID.findall(LABEL.sub(" ", broken)) == ["X", "O"]
    assert BAD_ID.findall(LABEL.sub(" ", 'F{"¿Errores, omisiones o inexactitudes?"}')) == []
