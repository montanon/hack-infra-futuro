"""Short excerpts of ST5's original DIA, one per theme with findings, for the fixture's ``dia_excerpts`` (HIF-246).

For each theme, the passage under the numeral the theme's first located finding cites (``Cap. 1,
1.6.4``); without one, the start of the theme's DIA chapter body (after the index). Contact data
(e-mails, RUTs, phone numbers) is removed; excerpts are capped at ``MAX_CHARS`` and still need a
human read for personal names before they are committed.
"""

import re
from typing import Any

from scripts.precedentes.common import FIXTURE, read_json, scratch, write_json

MAX_CHARS = 700
# The DIA chapter each theme's excerpt comes from when no finding locates a numeral.
CHAPTER_BY_THEME = {
    "descripcion_proyecto": 1,
    "contingencias": 2,
    "art11": 3,
    "planes_regionales": 4,
    "pladeco": 4,
    "compatibilidad_territorial": 1,
    "normativa": 6,
    "pas": 6,
    "compromisos_voluntarios": 7,
    "ficha_resumen": 10,
    "otras": 6,
}
# Themes with no finding: the DIA passage that answers that ICSARA chapter (chapter, heading).
PASSAGE_BY_THEME = {
    "contingencias": (2, r"2\.8\s+MEDIDAS"),
    "art11": (3, r"3\.\s+ANTECEDENTES QUE JUSTIFIQUEN"),
    "pladeco": (4, r"4\.3\s+RELACIÓN"),
    "ficha_resumen": (10, r"10\.2\.\s+Partes"),
}
WHERE = re.compile(r"Cap\.\s*(\d+)(?:,\s*([\d.]+\d))?")
DOT_LEADERS = re.compile(r"\.{4,}")
CONTACT = re.compile(
    r"[\w.+-]+@[\w-]+\.[\w.]+|\b\d{1,2}\.?\d{3}\.?\d{3}-[\dkK]\b|\+?56[\s\d]{8,12}|\b(?:2|9)\s?\d{4}\s?\d{4}\b"
)
NOISE = re.compile(r"^\[(?:página \d+|repetido de [^\]]*)\]$")


def _chapter(filing: list[dict[str, str]], number: int) -> str | None:
    for section in filing:
        if section["chapter"].startswith(f"Cap. {number}."):
            return section["text"]
    return None


def _clean(lines: list[str]) -> str:
    text = " ".join(line for line in lines if not NOISE.match(line.strip()))
    text = CONTACT.sub("", re.sub(r"\s+", " ", text)).strip()
    if len(text) <= MAX_CHARS:
        return text
    return text[: MAX_CHARS - 1].rsplit(" ", 1)[0] + "…"


def _body_lines(text: str) -> list[str]:
    return [line for line in text.splitlines() if line.strip() and not DOT_LEADERS.search(line)]


def _passage(text: str, numeral: str | None) -> list[str]:
    lines = _body_lines(text)
    start = 0
    if numeral:
        heading = re.compile(rf"^{re.escape(numeral)}\.?\s+\S")
        # The last match: an index copy of the heading comes before the body.
        start = max((i for i, line in enumerate(lines) if heading.match(line.strip())), default=-1)
        if start < 0:
            return []
    else:
        # Skip the cover and index: start at the chapter's first numbered heading with prose after it.
        title = re.compile(r"^\d+\s+[A-ZÁÉÍÓÚ]{4,}")
        start = next((i for i, line in enumerate(lines) if title.match(line.strip())), 0)
    return lines[start : start + 40]


def dia_excerpts(filing: list[dict[str, str]], findings: list[dict[str, Any]]) -> dict[str, str]:
    out: dict[str, str] = {}
    for theme in dict.fromkeys(f["theme"] for f in findings):
        lines: list[str] = []
        home = f"Cap. {CHAPTER_BY_THEME[theme]},"
        # Only a finding located in the theme's own DIA chapter picks the passage.
        for finding in findings:
            located = finding["theme"] == theme and (finding["where"] or "").startswith(home)
            match = WHERE.match(finding["where"] or "") if located else None
            if match and match.group(2):
                text = _chapter(filing, int(match.group(1)))
                lines = _passage(text, match.group(2)) if text else []
                if lines:
                    break
        if not lines:
            text = _chapter(filing, CHAPTER_BY_THEME[theme])
            lines = _passage(text, None) if text else []
        if lines:
            out[theme] = _clean(lines)
    return out


def _heading_passage(text: str, heading: str) -> list[str]:
    lines = _body_lines(text)
    pattern = re.compile(rf"^{heading}")
    start = max((i for i, line in enumerate(lines) if pattern.match(line.strip())), default=-1)
    return lines[start : start + 40] if start >= 0 else []


def fill_missing(filing: list[dict[str, str]], excerpts: dict[str, str]) -> dict[str, str]:
    """``excerpts`` plus one passage for every theme it lacks; existing excerpts stay as they are."""
    out = dict(excerpts)
    for theme, number in CHAPTER_BY_THEME.items():
        if theme in out:
            continue
        text = _chapter(filing, PASSAGE_BY_THEME.get(theme, (number, ""))[0]) or ""
        lines = _heading_passage(text, PASSAGE_BY_THEME[theme][1]) if theme in PASSAGE_BY_THEME else []
        lines = lines or _passage(text, None)
        if lines:
            out[theme] = _clean(lines)
    return out


def main() -> None:
    """Give every ICSARA chapter an excerpt in the committed fixture, changing nothing else."""
    fixture = read_json(FIXTURE)
    fixture["dia_excerpts"] = fill_missing(read_json(scratch("st5_filing.json")), fixture.get("dia_excerpts", {}))
    write_json(FIXTURE, fixture)
    for theme, text in fixture["dia_excerpts"].items():
        print(f"{len(text):>4}  {theme}")


if __name__ == "__main__":
    main()
