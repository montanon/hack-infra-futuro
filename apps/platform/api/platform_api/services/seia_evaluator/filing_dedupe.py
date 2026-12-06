"""Deterministic removal of repeated text from a filing, before the model reads it (HIF-147).

A DIA repeats itself: page headers and footers on every page, and whole passages copied between
chapters (the Ficha resumen restates much of the description). Only identical text goes:

- **Page headers and footers.** Within a section, a line among the first or last two of a page
  whose text edges at least half the pages (and at least 3) is dropped there. Only the page number
  may differ: a ``p. N`` or ``N de M`` reference, or a first or last figure equal to the page's
  ``[página N]``. Any other figure must match, so table rows that differ in a figure all stay.
- **Repeated lines.** Across the whole filing, in order, a line longer than ``MIN_REPEAT_CHARACTERS``
  that already appeared is replaced by ``[repetido de <sección>, p. N]``, naming where it first
  appeared. Consecutive repeated lines collapse into one marker; a short line inside such a run
  goes with it only if it also appeared before.

So a figure that differs between chapters stays, in both places: the lines are not identical.
Pages are the ``[página N]`` lines the extraction writes; text before the first one has no page.
Nothing is summarised or reworded, and the caller's request is not changed.
"""

import math
import re
from collections import Counter
from dataclasses import dataclass
from enum import StrEnum

from platform_api.services.seia_evaluator.evaluation_contracts import FilingSection, RoundOneRequest

PAGE_MARKER = re.compile(r"^\[página (\d+)\]$")
# Lines up to this length ("Sí", "Tabla 3", a lone figure) are too generic to call a repetition.
MIN_REPEAT_CHARACTERS = 20
EDGE_LINES = 2
MIN_HEADER_PAGES = 3
# A rough size for logs, not a tokenizer: Spanish prose runs at about 4 characters per token.
CHARACTERS_PER_TOKEN = 4

_SPACES = re.compile(r"\s+")
_DIGITS = re.compile(r"\d+")
_PAGE_REFERENCE = re.compile(r"\b(?:p|pp|pág|página)\.?\s*\d+|\b\d+\s+de\s+\d+\b", re.IGNORECASE)


class InputVariant(StrEnum):
    """What the agent reads: the filing as given, or with repeated text removed."""

    FULL = "full"
    DEDUPE = "dedupe"


@dataclass(frozen=True)
class DedupeCounts:
    """How many non-empty lines each rule removed: page headers and footers, and repeated lines."""

    header_lines: int
    repeated_lines: int


@dataclass(frozen=True)
class InputSize:
    """The prompt's filing, measured as the JSON the agent receives."""

    characters: int
    estimated_tokens: int

    @classmethod
    def of(cls, request: RoundOneRequest) -> "InputSize":
        characters = len(request.model_dump_json(indent=2))
        return cls(characters, math.ceil(characters / CHARACTERS_PER_TOKEN))


def _key(line: str) -> str:
    return _SPACES.sub(" ", line).strip()


def _pages(text: str) -> list[tuple[int | None, list[str]]]:
    """The section's lines, grouped by page; each page's list starts with its marker line."""
    pages: list[tuple[int | None, list[str]]] = [(None, [])]
    for line in text.split("\n"):
        if marker := PAGE_MARKER.match(line):
            pages.append((int(marker.group(1)), []))
        pages[-1][1].append(line)
    return pages if pages[0][1] else pages[1:]


def _edge_indexes(lines: list[str]) -> list[int]:
    """The first and last ``EDGE_LINES`` non-empty lines of a page, past its marker."""
    body = [i for i, line in enumerate(lines) if line.strip() and not PAGE_MARKER.match(line)]
    return sorted(set(body[:EDGE_LINES] + body[-EDGE_LINES:]))


def _edge_keys(line: str, page: int) -> set[str]:
    """``line`` whitespace-normalised, as is and with its page number, and nothing else, replaced by ``#``."""
    exact = _key(line)
    key, references = _PAGE_REFERENCE.subn("#", exact)
    if not references:
        figures = list(_DIGITS.finditer(key))
        for figure in figures[-1:] + figures[:1]:
            if int(figure.group()) == page:
                key = key[: figure.start()] + "#" + key[figure.end() :]
                break
    return {exact, key}


def _without_headers(pages: list[tuple[int | None, list[str]]]) -> tuple[list[tuple[int | None, list[str]]], int]:
    """The pages without their headers and footers, and how many lines that removed."""
    numbered = [(number, lines) for number, lines in pages if number is not None]
    edges = Counter(
        key
        for number, lines in numbered
        for key in set().union(*(_edge_keys(lines[i], number) for i in _edge_indexes(lines)))
    )
    needed = max(MIN_HEADER_PAGES, math.ceil(len(numbered) / 2))
    headers = {key for key, count in edges.items() if count >= needed}
    if not headers:
        return pages, 0
    cleaned = []
    removed = 0
    for number, lines in pages:
        drop = (
            {i for i in _edge_indexes(lines) if _edge_keys(lines[i], number) & headers} if number is not None else set()
        )
        removed += len(drop)
        cleaned.append((number, [line for i, line in enumerate(lines) if i not in drop]))
    return cleaned, removed


def dedupe_filing(filing: list[FilingSection]) -> tuple[list[FilingSection], DedupeCounts]:
    """``filing`` without page headers and footers, and with later copies of a line replaced by a marker."""
    seen: dict[str, str] = {}  # line -> where it first appeared
    result = []
    header_lines = repeated_lines = 0
    for section in filing:
        out: list[str] = []
        pages, removed = _without_headers(_pages(section.text))
        header_lines += removed
        for number, lines in pages:
            where = f"{section.chapter}, p. {number}" if number is not None else section.chapter
            in_run = False
            blanks: list[str] = []
            for line in lines:
                key = _key(line)
                if not key:
                    blanks.append(line)
                    continue
                repeated = key in seen and not PAGE_MARKER.match(line)
                if repeated and (in_run or len(key) > MIN_REPEAT_CHARACTERS):
                    repeated_lines += 1
                    if not in_run:
                        out.extend(blanks)
                        out.append(f"[repetido de {seen[key]}]")
                        in_run = True
                    blanks = []
                    continue
                out.extend(blanks)
                blanks = []
                out.append(line)
                in_run = False
                seen.setdefault(key, where)
            out.extend(blanks)
        result.append(section.model_copy(update={"text": "\n".join(out)}))
    return result, DedupeCounts(header_lines, repeated_lines)


def prepare_round_one_request(
    request: RoundOneRequest, variant: InputVariant
) -> tuple[RoundOneRequest, InputSize, InputSize, DedupeCounts | None]:
    """The request the agent reads for ``variant``, its size before and after, and the dedupe's counts."""
    before = InputSize.of(request)
    if variant is InputVariant.FULL:
        return request, before, before, None
    filing, counts = dedupe_filing(request.filing)
    prepared = request.model_copy(update={"filing": filing})
    return prepared, before, InputSize.of(prepared), counts
