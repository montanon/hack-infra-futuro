"""Assemble the committed blind-test fixture from the scratch outputs (HIF-246).

Reads ``funnel.json``, ``findings_raw.json``, ``measure_raw.json``, ``st5_icsara1.json`` and
``reveal.json`` (the hand-verified pairs: ``[{"finding_id", "sea_obs_id"}]``) from the scratch
directory and writes ``apps/platform/web/src/features/precedents/fixture.json``. A missing model
output leaves its part empty or null; nothing is invented.
Run: ``uv run python -m scripts.precedentes.build_fixture``.
"""

import csv
from collections import Counter
from datetime import date
from pathlib import Path
from typing import Any

from hif_similares.themes import THEME_BY_ICSARA_CHAPTER
from scripts.precedentes.common import (
    EXPEDIENTES_DIR,
    FIXTURE,
    GOLD_CSV,
    PRECEDENT_ID,
    SUBJECT_ID,
    read_json,
    scratch,
    write_json,
)
from scripts.precedentes.excerpts import dia_excerpts

EXCERPT_CHARS = 300
METHOD = (
    "Un segundo modelo comparó cada advertencia del agente con las 125 observaciones reales del primer "
    "ICSARA de ST5 y contó solo las que piden lo mismo en concreto; las etiquetas de detectabilidad "
    "vienen del gold del equipo."
)


def _detectable_total() -> int:
    with GOLD_CSV.open(encoding="utf-8") as handle:
        return sum(1 for row in csv.DictReader(handle) if row["label"] == "pre_filing_detectable")


def _optional(path: Path) -> Any:
    return read_json(path) if path.exists() else None


def _excerpt(text: str) -> str:
    if len(text) <= EXCERPT_CHARS:
        return text
    cut = text[: EXCERPT_CHARS - 1].rsplit(" ", 1)[0]
    return cut + "…"


def _subject(funnel: dict[str, Any], icsara1_total: int) -> dict[str, Any]:
    subject = funnel["subject"]
    hitos = read_json(EXPEDIENTES_DIR / f"{SUBJECT_ID}.json")["hitos"]
    rounds = sum(1 for key in hitos if key.startswith("icsara_"))
    # Calendar days between the inventory's filing and rating dates (FECHA_PRESENTACION → FECHA_CALIFICACION).
    days = (date.fromisoformat(subject["rated_on"]) - date.fromisoformat(subject["filed_on"])).days
    return {
        "expediente": SUBJECT_ID,
        "name": subject["name"],
        "comuna": subject["comuna"],
        "instrument": subject["instrument"],
        "filed_on": subject["filed_on"],
        "lon": subject["lon"],
        "lat": subject["lat"],
        "icsara1_total": icsara1_total,
        "icsara_rounds": rounds or None,
        "days_to_rca": days,
    }


def _findings(raw: dict[str, Any] | None, rows: list[dict[str, str]], project: str) -> list[dict[str, Any]]:
    if raw is None:
        return []
    by_id = {row["id"]: row for row in rows}
    weight = Counter(row["theme"] for row in rows)
    out = []
    for i, finding in enumerate(raw["findings"], start=1):
        first = by_id[finding["problem_ids"][0]]
        out.append(
            {
                "id": f"F{i:02d}",
                "theme": finding["theme"],
                "status": finding["status"],
                "advice": finding["advice"],
                "where": finding["where"] if finding["status"] != "no_encontrado" else None,
                "precedent": {
                    "expediente": PRECEDENT_ID,
                    "project": project,
                    "problem_id": first["id"],
                    "quote": first["summary"],
                },
                "weight": weight[finding["theme"]],
            }
        )
    return out


def build() -> dict[str, Any]:
    funnel = read_json(scratch("funnel.json"))
    raw = _optional(scratch("findings_raw.json"))
    measured = _optional(scratch("measure_raw.json"))
    icsara = read_json(scratch("st5_icsara1.json"))
    pairs = _optional(scratch("reveal.json")) or []
    precedent = next(p for p in funnel["precedents"] if p["expediente"] == PRECEDENT_ID)
    findings = _findings(raw, funnel["rows"], precedent["name"])
    known = {f["id"] for f in findings}
    chapters = [
        {"id": theme.value, "number": n, "title": title}
        for n, (title, theme) in enumerate(THEME_BY_ICSARA_CHAPTER.items(), start=1)
    ]
    return {
        "run": {
            "recorded_at": raw["recorded_at"] if raw else "",
            "model": raw["model"] if raw else "sin corrida",
            "input": (
                f"La DIA original de ST5 (capítulos 1 a 7 y 10) y {len(funnel['rows'])} observaciones "
                f"del primer ICSARA de {precedent['name']}"
            ),
        },
        "subject": _subject(funnel, len(icsara)),
        "funnel": funnel["funnel"],
        "precedents": funnel["precedents"],
        "chapters": chapters,
        "findings": findings,
        "reveal": [
            {
                "finding_id": p["finding_id"],
                "sea_obs_id": p["sea_obs_id"],
                "sea_text": _excerpt(icsara[p["sea_obs_id"]]),
            }
            for p in pairs
            if p["finding_id"] in known
        ],
        "dia_excerpts": dia_excerpts(read_json(scratch("st5_filing.json")), findings),
        "measured": {
            "total": len(icsara),
            "detectable_total": _detectable_total(),
            "matched": measured["matched"] if measured else None,
            "matched_detectable": measured["matched_detectable"] if measured else None,
            "method": METHOD,
        },
    }


def main() -> None:
    fixture = build()
    write_json(FIXTURE, fixture)
    print(
        f"wrote {FIXTURE}: {len(fixture['findings'])} findings, {len(fixture['reveal'])} pairs, {fixture['measured']}"
    )


if __name__ == "__main__":
    main()
