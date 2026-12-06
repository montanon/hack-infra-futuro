"""An ICSARA's observations, from its text as ``pdftotext -layout`` prints it: {number: text}.

The SEA numbers an ICSARA's observations 1 to n across its chapters, each starting at the line's first
column as ``N.`` followed by text, spaces or nothing (an empty entry). Some carry no space after the dot
(``990.Respecto``). The split follows the sequence: a line opens an observation only when it carries the
next expected number at column 0, so an indented sub-list, or one at column 0 numbered below the next
observation, stays inside its observation. A column-0 sub-list that reaches the next number exactly
cannot be told apart by numbering alone; the SEA indents its sub-lists.

Page furniture goes: page numbers (``12``, ``Página 3 de 9``) and lines repeated at the top or bottom of
at least half the pages. Chapter headings (``II. Área de influencia``) and a topic heading closing an
observation are not observation text: one short capitalised line with no closing punctuation, set apart
by a blank line or printed at column 0 after indented lines (a heading right after a page break). A line
ending in a period is a sentence and always stays. Layout whitespace collapses: lines join into paragraphs, paragraphs are split by a blank line, and
a page break does not split one. The words are otherwise kept as printed.
"""

import re
from collections import Counter

START = re.compile(r"^ {0,4}(\d{1,5})\.(?=\s|$|[^\d\s])\s*(.*)$")
PAGE_NUMBER = re.compile(r"^(p[áa]gina\s+)?\d{1,4}(\s+de\s+\d{1,4})?$", re.IGNORECASE)
CHAPTER_HEADING = re.compile(r"^[IVXL]+\.\s+\S")
HEADING_MAX = 80
HEADING_LINES = 2
CLOSING = '.:;,)]”"»'
EDGE = 2  # lines at the top and at the bottom of a page that can be furniture


def _edges(lines: list[str]) -> list[int]:
    """Indexes of a page's first and last ``EDGE`` non-blank lines."""
    filled = [i for i, line in enumerate(lines) if line.strip()]
    return sorted(set(filled[:EDGE] + filled[-EDGE:]))


def _body_lines(text: str) -> list[str]:
    """The text's lines without page furniture, pages joined so a paragraph runs across a break."""
    pages = [page.split("\n") for page in text.split("\f")]
    edge_counts = Counter(
        line for lines in pages for line in {lines[i].strip() for i in _edges(lines)} if not PAGE_NUMBER.match(line)
    )
    repeated = {line for line, n in edge_counts.items() if n >= max(2, len(pages) // 2)}
    out: list[str] = []
    for lines in pages:
        edges = set(_edges(lines))
        kept = [
            line
            for i, line in enumerate(lines)
            if i not in edges or not (PAGE_NUMBER.match(line.strip()) or line.strip() in repeated)
        ]
        while kept and not kept[-1].strip():
            kept.pop()
        while out and not out[-1].strip() and kept and not kept[0].strip():
            kept.pop(0)
        out.extend(kept)
    return out


def _paragraphs(lines: list[str]) -> list[list[str]]:
    paragraphs: list[list[str]] = [[]]
    for line in lines:
        if line.strip():
            paragraphs[-1].append(" ".join(line.split()))
        elif paragraphs[-1]:
            paragraphs.append([])
    return [p for p in paragraphs if p]


def _is_heading_line(line: str) -> bool:
    """A chapter heading, or a topic title: short, capitalised, with no closing punctuation. A line
    ending in a period is a sentence, never dropped."""
    line = line.strip()
    if CHAPTER_HEADING.match(line):
        return True
    return len(line) <= HEADING_MAX and line[:1].isupper() and not line.endswith(tuple(CLOSING))


def _is_heading(paragraph: list[str]) -> bool:
    return len(paragraph) == 1 and _is_heading_line(paragraph[0])


def _without_trailing_heading(lines: list[str]) -> list[str]:
    """Drop up to ``HEADING_LINES`` heading lines at column 0 closing an observation whose other lines
    are indented: a topic heading printed right after a page break, with no blank line to set it apart.
    A column-0 sentence closing the observation (after a table, say) is kept."""
    filled = [i for i, line in enumerate(lines) if line.strip()]
    column_0 = 0
    while column_0 < len(filled) - 1 and not lines[filled[-1 - column_0]][0].isspace():
        column_0 += 1
    if column_0 > HEADING_LINES or column_0 == len(filled) - 1:
        return lines
    heading = 0
    while heading < column_0 and _is_heading_line(lines[filled[-1 - heading]]):
        heading += 1
    return lines[: filled[-heading]] if heading else lines


def _text(lines: list[str]) -> str:
    lines = _without_trailing_heading(lines)
    paragraphs = [p for p in _paragraphs(lines) if not CHAPTER_HEADING.match(p[0]) or len(p) > 1]
    if len(paragraphs) > 1 and _is_heading(paragraphs[-1]):
        paragraphs.pop()
    return "\n\n".join(" ".join(p) for p in paragraphs)


def parse_observations(text: str) -> dict[int, str]:
    """{observation number: text} in the order of the sequence; an empty entry maps to ``""``."""
    found: dict[int, list[str]] = {}
    current: list[str] | None = None
    for line in _body_lines(text):
        match = START.match(line)
        if match and int(match[1]) == len(found) + 1:
            current = [match[2]]
            found[int(match[1])] = current
        elif current is not None:
            current.append(line)
    return {number: _text(lines) for number, lines in found.items()}
