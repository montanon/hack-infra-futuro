"""Deterministic checks of what a DIA must contain, given to the model as evidence (switch ``--checks``, HIF-147).

The checklist is ``dia_mandatory_contents.json``: one item per content the regulation requires
(Ley 19.300, RSEIA), each with its article, built from the official text and never from a case.
Each item's detector is a keyword heuristic over the (deduped) filing text:

- ``heading``: patterns for the item's heading. A section whose chapter name matches, or a short
  line that starts with one (after an optional number such as ``4.2`` or ``a)``), opens a window
  that runs to the next heading line matching ``stop``, or to the end of the section. Without a
  heading in the item, the window is the whole filing.
- ``elements``: required elements, each a list of patterns, searched inside the windows. An item
  whose heading is not found is searched over the whole filing, and is ``possibly_missing``.

An item is ``present`` when its heading (if any) and all its elements are found; otherwise
``possibly_missing``. Patterns match lowercase text without accents. The model decides: a
``possibly_missing`` item is evidence, not an observation (definition, section 4).
"""

import json
import re
import unicodedata
from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path

from platform_api.services.seia_evaluator.evaluation_contracts import FilingSection, Instrument, RoundOneRequest
from platform_api.services.seia_evaluator.filing_dedupe import PAGE_MARKER

CHECKLIST_PATH = Path(__file__).with_name("dia_mandatory_contents.json")
# A heading is a short line; longer lines are prose that may mention the heading's words.
MAX_HEADING_CHARACTERS = 120
MAX_EXCERPT_CHARACTERS = 100
_NUMBERING = r"^(?:(?:cap(?:itulo)?\.?\s*)?[0-9ivxl]+(?:[.\-][0-9]+)*[.)\-:]?\s+|[a-h][.)]\s+)?"


class CheckStatus(StrEnum):
    PRESENT = "present"
    POSSIBLY_MISSING = "possibly_missing"


@dataclass(frozen=True)
class Element:
    name: str
    patterns: tuple[re.Pattern[str], ...]
    article: str | None


@dataclass(frozen=True)
class ChecklistItem:
    item_id: str
    article: str
    icsara_chapter: str
    applies: str
    requirement: str
    heading: tuple[re.Pattern[str], ...]
    stop: tuple[re.Pattern[str], ...]
    elements: tuple[Element, ...]


@dataclass(frozen=True)
class Hit:
    """Where an element (or the heading) was found: the filing section, the page if known, and the line."""

    name: str
    chapter: str
    page: int | None
    excerpt: str


@dataclass(frozen=True)
class CheckResult:
    item: ChecklistItem
    status: CheckStatus
    heading_found: bool
    found: tuple[Hit, ...]
    missing: tuple[str, ...]


@dataclass(frozen=True)
class ChecksSummary:
    """The checks for the run metadata, without filing text: counts and the ids of the possibly missing items."""

    applicable: bool
    items: int
    present: int
    possibly_missing: list[str]


@dataclass(frozen=True)
class _Line:
    chapter: str
    page: int | None
    text: str
    key: str


def normalize(text: str) -> str:
    """Lowercase, without accents, with whitespace collapsed: the form every pattern matches."""
    decomposed = unicodedata.normalize("NFKD", text.lower())
    return re.sub(r"\s+", " ", "".join(c for c in decomposed if not unicodedata.combining(c))).strip()


def _compile(patterns: list[str]) -> tuple[re.Pattern[str], ...]:
    return tuple(re.compile(pattern) for pattern in patterns)


def load_checklist(path: Path = CHECKLIST_PATH) -> tuple[ChecklistItem, ...]:
    raw = json.loads(path.read_text(encoding="utf-8"))
    return tuple(
        ChecklistItem(
            item_id=item["id"],
            article=item["article"],
            icsara_chapter=item["icsara_chapter"],
            applies=item["applies"],
            requirement=item["requirement"],
            heading=_compile([_NUMBERING + f"(?:{p})" for p in item.get("heading", [])]),
            stop=_compile([_NUMBERING + f"(?:{p})" for p in item.get("stop", [])]),
            elements=tuple(
                Element(element["name"], _compile(element["patterns"]), element.get("article"))
                for element in item["elements"]
            ),
        )
        for item in raw["items"]
    )


CHECKLIST = load_checklist()


def _lines(filing: list[FilingSection]) -> list[list[_Line]]:
    sections = []
    for section in filing:
        page: int | None = None
        lines = []
        for text in section.text.split("\n"):
            if marker := PAGE_MARKER.match(text):
                page = int(marker.group(1))
            elif text.strip():
                lines.append(_Line(section.chapter, page, text.strip(), normalize(text)))
        sections.append(lines)
    return sections


def _is_heading(line: _Line, patterns: tuple[re.Pattern[str], ...]) -> bool:
    return len(line.key) <= MAX_HEADING_CHARACTERS and any(p.match(line.key) for p in patterns)


def _windows(item: ChecklistItem, filing: list[FilingSection], sections: list[list[_Line]]) -> list[list[_Line]]:
    """The stretches of the filing under the item's heading; empty when the heading is nowhere."""
    windows = []
    for section, lines in zip(filing, sections, strict=True):
        if any(p.match(normalize(section.chapter)) for p in item.heading):
            windows.append(lines)
            continue
        for start, line in enumerate(lines):
            if _is_heading(line, item.heading):
                end = next((i for i in range(start + 1, len(lines)) if _is_heading(lines[i], item.stop)), len(lines))
                windows.append(lines[start:end])
    return windows


def _hit(name: str, line: _Line) -> Hit:
    return Hit(name, line.chapter, line.page, line.text[:MAX_EXCERPT_CHARACTERS])


def check_item(item: ChecklistItem, filing: list[FilingSection], sections: list[list[_Line]]) -> CheckResult:
    windows = _windows(item, filing, sections) if item.heading else []
    heading_found = not item.heading or bool(windows)
    searched = windows or sections
    found = [_hit("encabezado", window[0]) for window in windows[:1] if window]
    missing = [] if heading_found else ["encabezado"]
    for element in item.elements:
        line = next((ln for lines in searched for ln in lines if any(p.search(ln.key) for p in element.patterns)), None)
        if line is None:
            missing.append(element.name)
        else:
            found.append(_hit(element.name, line))
    status = CheckStatus.POSSIBLY_MISSING if missing else CheckStatus.PRESENT
    return CheckResult(item, status, heading_found, tuple(found), tuple(missing))


def run_mandatory_checks(request: RoundOneRequest) -> list[CheckResult]:
    """Every checklist item over the filing; none for an EIA, whose contents the checklist does not cover."""
    if request.project.instrument is not Instrument.DIA:
        return []
    sections = _lines(request.filing)
    return [check_item(item, request.filing, sections) for item in CHECKLIST]


def summarize_checks(request: RoundOneRequest, results: list[CheckResult]) -> ChecksSummary:
    missing = [r.item.item_id for r in results if r.status is CheckStatus.POSSIBLY_MISSING]
    applicable = request.project.instrument is Instrument.DIA
    return ChecksSummary(applicable, len(results), len(results) - len(missing), missing)


def _where(hit: Hit) -> str:
    return f"{hit.chapter}, p. {hit.page}" if hit.page is not None else hit.chapter


def render_check_evidence(results: list[CheckResult]) -> str:
    """The checks as the evidence block of the prompt, in Spanish; empty when there are none."""
    if not results:
        return ""
    lines = [
        "## Evidencia: chequeos deterministas de contenidos obligatorios de la DIA",
        "",
        "Un programa buscó en la presentación, con palabras clave, cada contenido que exige la norma. "
        "Es evidencia, no observaciones: confírmala en la presentación (definición, sección 4).",
        "",
    ]
    for result in results:
        item = result.item
        scope = "bajo su encabezado" if item.heading and result.heading_found else "en toda la presentación"
        found = "; ".join(
            f"{hit.name}: «{hit.excerpt}» ({_where(hit)})"
            + (f" [{element.article}]" if (element := _element(item, hit.name)) and element.article else "")
            for hit in result.found
        )
        lines.append(
            f"- `{item.item_id}` ({item.article}; capítulo {item.icsara_chapter}; aplica: {item.applies}): "
            f"**{result.status}**. {item.requirement} Buscado {scope}."
            + (f" Encontrado: {found}." if found else "")
            + (f" No encontrado: {', '.join(result.missing)}." if result.missing else "")
        )
    return "\n".join(lines)


def _element(item: ChecklistItem, name: str) -> Element | None:
    return next((element for element in item.elements if element.name == name), None)
