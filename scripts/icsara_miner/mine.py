"""Orchestration of the offline ICSARA miner: manifests + downloaded PDFs → artifacts.

Reads one expediente's manifest rows (``scripts.expediente_pack.manifest``), finds the
downloaded PDF of each observation actuación under ``docs/<id>/evaluacion/<NNN>_*/``,
extracts its text with ``pdftotext -layout`` (OCR with ``tesseract -l spa`` only for
scans, and only when the binaries exist), parses observations
(``scripts.icsara_miner.parse``) and assembles a ``problems/<id>.json`` payload in the
HIF-37 format.

Honesty rules (the issue's acceptance criteria):

- ``detectable`` is always ``false``: pre-filing detectability cannot be assessed without
  reading the filed DIA, which the miner does not do.
- ``kind`` is a keyword heuristic over the observation's own text; ``null`` when unstated.
- ``agency`` stays ``null`` unless the observation declares the body or a pronouncement
  oficio of the same expediente matches by token overlap; the count of unattributed
  observations is declared in coverage.
- An ICSARA row whose PDF is missing or unparseable goes to
  ``problems_coverage.not_mined_rows`` with its reason; nothing is invented.
- Personal data: the parser starts at the first chapter (the preamble names the titular's
  representative and the evaluator) and stops at the signature/distribution block; e-mail
  addresses are stripped from summaries.
"""

import shutil
import subprocess
import tempfile
from collections.abc import Callable, Sequence
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from hif_similares.themes import THEME_BY_ICSARA_CHAPTER
from scripts.expediente_pack.manifest import RawRow, load_actuaciones
from scripts.icsara_miner.attribution import attribute_agency
from scripts.icsara_miner.extract import (
    classify_kind,
    extract_citations,
    extract_evidence_refs,
    extract_round1_citations,
)
from scripts.icsara_miner.parse import parse_icsara_text, split_oficio_items, summarize

_MIN_TEXT_CHARS = 200
_OCR_DPI = "150"

# ``extract_text`` receives ``(data_dir, actuacion_row)`` and returns the PDF text, or
# ``None`` when the row has no extractable text. Injectable so tests never touch a PDF.
ExtractText = Callable[[Path, int], str | None]

_OUTCOME_RANK = {"complement": 0, "reformulate": 1, "reiterated": 2}


def find_actuacion_docs(data_dir: Path, expediente_id: str, row: int) -> list[Path]:
    """PDFs downloaded for one manifest row; the folder name carries the zero-padded row."""
    base = data_dir / "docs" / expediente_id / "evaluacion"
    if not base.is_dir():
        return []
    prefix = f"{row:03d}_"
    pdfs: list[Path] = []
    for folder in sorted(base.iterdir()):
        if folder.is_dir() and folder.name.startswith(prefix):
            pdfs.extend(sorted(p for p in folder.iterdir() if p.suffix.lower() == ".pdf"))
    return pdfs


def _ocr_pdf(pdf: Path) -> str | None:
    """OCR a scanned PDF page by page; ``None`` when the tools are absent or fail."""
    if shutil.which("pdftoppm") is None or shutil.which("tesseract") is None:
        return None
    with tempfile.TemporaryDirectory() as tmp:
        prefix = str(Path(tmp) / "page")
        rendered = subprocess.run(
            ["pdftoppm", "-r", _OCR_DPI, "-png", str(pdf), prefix], capture_output=True, check=False, timeout=300
        )
        if rendered.returncode != 0:
            return None
        texts: list[str] = []
        for image in sorted(Path(tmp).glob("page-*.png")):
            ocr = subprocess.run(
                ["tesseract", str(image), "stdout", "-l", "spa"],
                capture_output=True,
                text=True,
                check=False,
                timeout=120,
            )
            if ocr.returncode == 0:
                texts.append(ocr.stdout)
    text = "\n".join(texts)
    return text if len(text.strip()) >= _MIN_TEXT_CHARS else None


def _pdftotext(pdf: Path) -> str | None:
    try:
        result = subprocess.run(
            ["pdftotext", "-layout", str(pdf), "-"], capture_output=True, text=True, check=False, timeout=120
        )
    except (FileNotFoundError, subprocess.TimeoutExpired):
        return None
    if result.returncode != 0:
        return None
    text = result.stdout
    return text if len(text.strip()) >= _MIN_TEXT_CHARS else None


def extract_pdf_text(pdf: Path) -> str | None:
    """Text of one PDF: ``pdftotext -layout``; OCR (``tesseract -l spa``) only for scans."""
    text = _pdftotext(pdf)
    if text is not None:
        return text
    return _ocr_pdf(pdf)


def _default_extractor(expediente_id: str) -> ExtractText:
    def extract(data_dir: Path, row: int) -> str | None:
        pdfs = find_actuacion_docs(data_dir, expediente_id, row)
        if not pdfs:
            return None
        return extract_pdf_text(pdfs[0])

    return extract


def _is_icsara(row: RawRow) -> bool:
    doc_type = row.doc_type.lower()
    return "informe consolidado" in doc_type and "aclaraciones" in doc_type


def _is_pronouncement_oficio(row: RawRow) -> bool:
    return row.doc_type.lower().startswith("oficio pronunciamiento")


def _load_oficios(data_dir: Path, rows: Sequence[RawRow], extract_text: ExtractText) -> list[tuple[str, list[str]]]:
    """Pronouncement oficios of the expediente as ``(raw sender, request items)``."""
    oficios: list[tuple[str, list[str]]] = []
    for row in rows:
        if not _is_pronouncement_oficio(row) or row.sender is None:
            continue
        text = extract_text(data_dir, row.row)
        if text is None:
            continue
        items = split_oficio_items(text)
        if items:
            oficios.append((row.sender, items))
    return oficios


def _merge_outcomes(citations: list[tuple[str, str]], into: dict[str, str]) -> None:
    for label, outcome in citations:
        current = into.get(label)
        if current is None or _OUTCOME_RANK[outcome] > _OUTCOME_RANK[current]:
            into[label] = outcome


def build_problems_artifact(
    problems: list[dict[str, Any]],
    mined_rows: Sequence[int],
    not_mined_rows: Sequence[int],
    unattributed: int,
    notes: dict[int, str],
) -> dict[str, Any]:
    """Assemble the ``problems/<id>.json`` payload in the HIF-37 format plus coverage."""
    level = "none" if not mined_rows else ("full" if not not_mined_rows else "partial")
    return {
        "problems": problems,
        "problems_coverage": {
            "mined_rows": sorted(mined_rows),
            "not_mined_rows": sorted(not_mined_rows),
            "level": level,
            "note": (
                "Mined offline from the expediente's ICSARA PDFs (scripts/icsara_miner, HIF-85). "
                "detectable is always false: pre-filing detectability needs the filed DIA, which "
                "the miner does not read. kind is a keyword heuristic over each observation's own "
                "text; null when the text does not state it. agency attribution cross-references "
                "the expediente's pronouncement oficios; unattributable observations keep null. "
                "Known limitation: summaries strip e-mails but do not redact person names "
                "appearing mid-sentence in an observation's body; artifact review is required "
                "before any mined artifact is committed (ADR-0025)."
            ),
            "unattributed": unattributed,
            "unmined_reasons": {str(row): notes[row] for row in sorted(not_mined_rows)},
        },
    }


_FIRST_REVIEWED_ROUND = 2  # round-2+ ICSARAs cite the round-1 answers


def _parse_rounds(
    data_dir: Path,
    expediente_id: str,
    icsara_rows: Sequence[RawRow],
    extract_text: ExtractText,
) -> tuple[list[tuple[int, RawRow, Any]], dict[int, str]]:
    """Parse each ICSARA actuación; unmined rows land in the returned reasons dict."""
    parsed_rounds: list[tuple[int, RawRow, Any]] = []
    not_mined: dict[int, str] = {}
    for round_no, row in enumerate(icsara_rows, start=1):
        if not find_actuacion_docs(data_dir, expediente_id, row.row):
            not_mined[row.row] = "no PDF downloaded for this actuación"
            continue
        text = extract_text(data_dir, row.row)
        if text is None:
            not_mined[row.row] = "no extractable text (scanned PDF or extraction failure)"
            continue
        parsed = parse_icsara_text(text)
        if not parsed.observations:
            not_mined[row.row] = "no observations parsed from the extracted text"
            continue
        parsed_rounds.append((round_no, row, parsed))
    return parsed_rounds, not_mined


def _problem_outcome(round_no: int, label: str, obs_text: str, outcomes: dict[str, str]) -> str | None:
    if round_no == 1:
        return outcomes.get(label)
    # A later-round item's outcome is its own stance toward the answer it cites (the gold
    # round-2 CSV uses the column the same way) — including PAC-thread answers, which
    # round-1 attribution excludes. Items that cite nothing keep null.
    outcome = None
    for citation in extract_citations(obs_text):
        if outcome is None or _OUTCOME_RANK[citation.outcome] > _OUTCOME_RANK[outcome]:
            outcome = citation.outcome
    return outcome


def _build_problems(
    parsed_rounds: Sequence[tuple[int, RawRow, Any]],
    outcomes: dict[str, str],
    oficios: Sequence[tuple[str, list[str]]],
) -> list[dict[str, Any]]:
    problems: list[dict[str, Any]] = []
    for round_no, row, parsed in parsed_rounds:
        for chapter, obs in parsed.observations:
            padded = obs.label.zfill(3) if obs.label.isdigit() else obs.label
            problems.append(
                {
                    "id": f"R{round_no}-C{chapter.number}-{padded}",
                    "round": round_no,
                    "actuacion_row": row.row,
                    "theme": chapter.theme,
                    "kind": classify_kind(obs.text),
                    "detectable": False,
                    "evidence_refs": list(extract_evidence_refs(obs.text)),
                    "outcome": _problem_outcome(round_no, obs.label, obs.text, outcomes),
                    "summary": summarize(obs.text),
                    "agency": attribute_agency(obs.text, oficios),
                }
            )
    return problems


def mine_expediente(data_dir: Path, expediente_id: str, extract_text: ExtractText | None = None) -> dict[str, Any]:
    """Mine one expediente's ICSARA actuaciones into a problems artifact payload."""
    if extract_text is None:
        extract_text = _default_extractor(expediente_id)
    recursos_stem = (
        f"{expediente_id}-recursos" if (data_dir / "manifests" / f"{expediente_id}-recursos.txt").is_file() else None
    )
    rows = load_actuaciones(data_dir, expediente_id, recursos_stem)
    icsara_rows = sorted(
        (r for r in rows if _is_icsara(r)),
        key=lambda r: (r.dt or datetime.min.replace(tzinfo=UTC), r.row),
    )
    oficios = _load_oficios(data_dir, rows, extract_text)
    parsed_rounds, not_mined = _parse_rounds(data_dir, expediente_id, icsara_rows, extract_text)

    outcomes: dict[str, str] = {}
    for round_no, _row, parsed in parsed_rounds:
        if round_no >= _FIRST_REVIEWED_ROUND:
            for _chapter, obs in parsed.observations:
                _merge_outcomes(extract_round1_citations(obs.text), into=outcomes)

    problems = _build_problems(parsed_rounds, outcomes, oficios)
    unattributed = sum(1 for problem in problems if problem["agency"] is None)
    mined_rows = [row.row for _round_no, row, _parsed in parsed_rounds]
    return build_problems_artifact(
        problems=problems,
        mined_rows=mined_rows,
        not_mined_rows=sorted(not_mined),
        unattributed=unattributed,
        notes=not_mined,
    )


def compare_with_gold(problems: list[dict[str, Any]], gold_rows: list[dict[str, str]]) -> dict[str, Any]:
    """Compare mined problems against gold CSV rows keyed by ``obs_id``.

    Reports which gold observations the miner reproduces, which it misses (and, per
    artifact policy, never invents), which extra rows it produced, and per-observation
    outcome/theme agreement. ``dia_chapter`` and ``round2_outcome`` are the gold CSV
    columns; round-2 gold rows carry no ``dia_chapter`` and skip the theme comparison.
    """
    mined_by_id = {problem["id"]: problem for problem in problems}
    reproduced = [row["obs_id"] for row in gold_rows if row["obs_id"] in mined_by_id]
    missing = [row["obs_id"] for row in gold_rows if row["obs_id"] not in mined_by_id]
    extra = [problem["id"] for problem in problems if problem["id"] not in {row["obs_id"] for row in gold_rows}]
    outcome_agreement: dict[str, bool] = {}
    theme_agreement: dict[str, bool] = {}
    for row in gold_rows:
        problem = mined_by_id.get(row["obs_id"])
        if problem is None:
            continue
        gold_outcome = row.get("round2_outcome") or None
        outcome_agreement[row["obs_id"]] = problem["outcome"] == gold_outcome
        dia_chapter = row.get("dia_chapter")
        if dia_chapter:
            theme_agreement[row["obs_id"]] = problem["theme"] == THEME_BY_ICSARA_CHAPTER[dia_chapter].value
    return {
        "gold_total": len(gold_rows),
        "reproduced": len(reproduced),
        "missing": missing,
        "extra": extra,
        "outcome_agreement": outcome_agreement,
        "theme_agreement": theme_agreement,
    }
