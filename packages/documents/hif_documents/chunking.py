"""Deterministic chunking of parsed pages (design §5.6b "Chunking").

Breaks prefer detected headings (``3.2.1 Título``, ``4. Título``, ``CAPÍTULO ..``, ``ANEXO ..``), then paragraph
boundaries near ``target_chars``. A chunk never crosses a heading and never exceeds ``2 * target_chars``.
The same pages always give the same chunks. Pure: no I/O, no database, no storage.
"""

import re
import unicodedata
from collections.abc import Sequence
from dataclasses import dataclass

from hif_documents.pages import SkippedPage, TextPage

_MAX_HEADING_CHARS = 120
_NUMBERED = re.compile(r"^\s*(\d+(?:\.\d+)*)\.?\s+(\S.*?)\s*$")
_DIVISION = re.compile(r"^\s*(?:capitulo|anexo)\b", re.IGNORECASE)
_MD_HEADING = re.compile(r"^\s*(#{1,6})\s+(\S.*?)\s*#*\s*$")
_PARA_SEP = "\n\n"


@dataclass(frozen=True)
class Chunk:
    chunk_no: int
    page_from: int
    page_to: int
    heading_path: tuple[str, ...]
    text: str
    has_ocr: bool = False


@dataclass(frozen=True)
class _Line:
    text: str
    page: int


@dataclass(frozen=True)
class _Piece:
    text: str
    page_from: int
    page_to: int
    continues: bool  # joins the previous piece with a newline: it came from the same paragraph


def _fold(s: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", s) if not unicodedata.combining(c))


def _norm(s: str) -> str:
    return " ".join(_fold(s).casefold().split())


def _markdown_levels(markdown: str) -> dict[str, int]:
    """Normalised heading text -> level (the number of ``#``), for the page's Markdown headings."""
    levels: dict[str, int] = {}
    for raw in markdown.split("\n"):
        m = _MD_HEADING.match(raw)
        if m:
            levels.setdefault(_norm(m.group(2)), len(m.group(1)))
    return levels


def _heading_level(line: str, md_levels: dict[str, int]) -> int | None:
    """0 for CAPÍTULO/ANEXO, N for a Markdown ``#`` depth or a number with N parts, None when not a heading."""
    stripped = line.strip()
    if not stripped or len(stripped) > _MAX_HEADING_CHARS:
        return None
    if _DIVISION.match(_fold(stripped)):
        return 0
    if _norm(stripped) in md_levels:
        return md_levels[_norm(stripped)]
    m = _NUMBERED.match(stripped)
    if m and m.group(2)[0].isalpha() and m.group(2)[0].isupper():
        return m.group(1).count(".") + 1
    return None


def _sections(pages: Sequence[TextPage | SkippedPage]) -> list[tuple[tuple[str, ...], list[_Line]]]:
    sections: list[tuple[tuple[str, ...], list[_Line]]] = [((), [])]
    stack: list[tuple[int, str]] = []
    for page in pages:
        if not isinstance(page, TextPage):
            continue
        md_levels = _markdown_levels(page.markdown)
        for raw in page.text.split("\n"):
            level = _heading_level(raw, md_levels)
            if level is not None:
                while stack and (level == 0 or stack[-1][0] >= level):
                    stack.pop()
                stack.append((level, raw.strip()))
                sections.append((tuple(label for _, label in stack), []))
            sections[-1][1].append(_Line(raw.rstrip(), page.page_no))
    return [s for s in sections if any(line.text.strip() for line in s[1])]


def _split_long(text: str, limit: int) -> list[str]:
    return [text[i : i + limit] for i in range(0, len(text), limit)]


def _paragraphs(lines: list[_Line]) -> list[list[_Line]]:
    paragraphs: list[list[_Line]] = [[]]
    for line in lines:
        if line.text.strip():
            paragraphs[-1].append(line)
        elif paragraphs[-1]:
            paragraphs.append([])
    return [p for p in paragraphs if p]


def _split_paragraph(para: list[_Line], target: int) -> list[_Piece]:
    pieces: list[_Piece] = []
    buf: list[_Line] = []
    for line in para:
        for part in _split_long(line.text.strip(), target):
            if buf and len("\n".join(b.text for b in buf)) + 1 + len(part) > target:
                pieces.append(_flush(buf, continues=bool(pieces)))
                buf = []
            buf.append(_Line(part, line.page))
    if buf:
        pieces.append(_flush(buf, continues=bool(pieces)))
    return pieces


def _pieces(lines: list[_Line], target: int) -> list[_Piece]:
    pieces: list[_Piece] = []
    for para in _paragraphs(lines):
        text = "\n".join(line.text for line in para).strip()
        if len(text) <= target:
            pieces.append(_Piece(text, para[0].page, para[-1].page, continues=False))
        else:
            pieces.extend(_split_paragraph(para, target))
    return pieces


def _flush(buf: list[_Line], *, continues: bool) -> _Piece:
    return _Piece("\n".join(b.text for b in buf), buf[0].page, buf[-1].page, continues)


def _chunk_section(
    path: tuple[str, ...], lines: list[_Line], target: int, overlap: int, first_no: int, *, ocr_pages: frozenset[int]
) -> list[Chunk]:
    out: list[Chunk] = []
    group: list[_Piece] = []

    def body_text(group: list[_Piece]) -> str:
        text = group[0].text
        for p in group[1:]:
            text += ("\n" if p.continues else _PARA_SEP) + p.text
        return text

    def emit() -> None:
        body = body_text(group)
        page_from, page_to = group[0].page_from, group[-1].page_to
        text = body
        if out and overlap:
            carried = out[-1].text[-overlap:]
            text = carried + _PARA_SEP + body
            page_from = min(page_from, out[-1].page_to)
        has_ocr = any(p in ocr_pages for p in range(page_from, page_to + 1))
        out.append(Chunk(first_no + len(out), page_from, page_to, path, text, has_ocr))

    for piece in _pieces(lines, target):
        if group and len(body_text([*group, piece])) > target:
            emit()
            group = []
        group.append(piece)
    if group:
        emit()
    return out


def chunk(pages: Sequence[TextPage | SkippedPage], *, target_chars: int = 1800, overlap: int = 200) -> list[Chunk]:
    if target_chars < 1 or not 0 <= overlap <= target_chars - len(_PARA_SEP):
        msg = "need target_chars >= 1 and 0 <= overlap <= target_chars - 2"
        raise ValueError(msg)
    ocr_pages = frozenset(p.page_no for p in pages if isinstance(p, TextPage) and p.ocr)
    chunks: list[Chunk] = []
    for path, lines in _sections(pages):
        chunks.extend(_chunk_section(path, lines, target_chars, overlap, len(chunks), ocr_pages=ocr_pages))
    return chunks
