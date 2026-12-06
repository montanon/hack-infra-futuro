"""The deterministic precedent funnel for ST5 and the precedent's usable round-1 rows (HIF-246).

Funnel over the SEIA inventory: data-center projects nationally → in the RM and filed before ST5 →
with a non-empty mined problems file → with round-1 rows. Writes ``funnel.json`` to the scratch
directory (no private text in it). Run: ``uv run python -m scripts.precedentes.funnel``.
"""

import csv
import re
from datetime import UTC, datetime
from typing import Any

from scripts.precedentes.common import PRECEDENT_ID, PROBLEMS_DIR, SEED_CSV, SUBJECT_ID, read_json, scratch, write_json

DATA_CENTER = re.compile(r"data ?cent|datacenter|centro de datos", re.IGNORECASE)
# A placeholder of the SEA's Ficha resumen form, e.g. "[Construcción/Operación/Cierre]": the row
# asks to fill a form template, not something about the project.
FORM_PLACEHOLDER = re.compile(r"\[[^\]]{3,}\]")
# A Ficha resumen row with no request in it is a heading of the SEA's form copied into the ICSARA.
REQUEST_VERB = re.compile(r"solicita|deber[áa]|aclar|present|rectific|ampli|incorpor", re.IGNORECASE)
# Personal-name markers; a row that matches is dropped and reported.
PERSON_MARKER = re.compile(r"\b(?:Sr|Sra|Srta|Don|Doña)\.?\s+[A-ZÁÉÍÓÚ]", re.UNICODE)


def _date(epoch_ms: str) -> str:
    return datetime.fromtimestamp(int(float(epoch_ms)) / 1000, tz=UTC).date().isoformat()


def _problems(expediente: str) -> list[dict[str, Any]]:
    path = PROBLEMS_DIR / f"{expediente}.json"
    if not path.exists():
        return []
    problems: list[dict[str, Any]] = read_json(path)["problems"]
    return problems


def precedent_rows(expediente: str = PRECEDENT_ID) -> tuple[list[dict[str, Any]], list[dict[str, str]]]:
    """Round-1 rows of the precedent that ask something of the project, and the dropped ones with why."""
    kept: list[dict[str, Any]] = []
    dropped: list[dict[str, str]] = []
    for row in _problems(expediente):
        if row["round"] != 1:
            continue
        summary = row["summary"]
        form_section = row["theme"] == "ficha_resumen" and not REQUEST_VERB.search(summary)
        if FORM_PLACEHOLDER.search(summary) or "REPRESENTANTE LEGAL" in summary or form_section:
            dropped.append({"id": row["id"], "why": "plantilla de la Ficha resumen"})
        elif PERSON_MARKER.search(summary):
            dropped.append({"id": row["id"], "why": "posible nombre de persona"})
        else:
            kept.append({"id": row["id"], "theme": row["theme"], "summary": summary})
    return kept, dropped


def funnel() -> dict[str, Any]:
    with SEED_CSV.open(encoding="utf-8") as handle:
        inventory = list(csv.DictReader(handle))
    by_id = {row["ID_EXPEDIENTE"]: row for row in inventory}
    subject = by_id[SUBJECT_ID]
    subject_filed = int(float(subject["FECHA_PRESENTACION"]))

    national = [r for r in inventory if DATA_CENTER.search(r["NOMBRE_PROYECTO"])]
    in_rm_before = [
        r
        for r in national
        if r["REGION"] == "RM"
        and r["ID_EXPEDIENTE"] != SUBJECT_ID
        and int(float(r["FECHA_PRESENTACION"])) < subject_filed
    ]
    mined = [r for r in in_rm_before if _problems(r["ID_EXPEDIENTE"])]
    round_one = [r for r in mined if any(p["round"] == 1 for p in _problems(r["ID_EXPEDIENTE"]))]

    precedents = []
    for row in mined:
        problems = _problems(row["ID_EXPEDIENTE"])
        has_round_one = any(p["round"] == 1 for p in problems)
        precedents.append(
            {
                "expediente": row["ID_EXPEDIENTE"],
                "name": row["NOMBRE_PROYECTO"],
                "comuna": row["COMUNAS"],
                "filed_on": _date(row["FECHA_PRESENTACION"]),
                "outcome": row["ESTADO_EVALUACION"],
                "lon": round(float(row["NUEVO_X"]), 6),
                "lat": round(float(row["NUEVO_Y"]), 6),
                "icsara": "primer ICSARA" if has_round_one else "solo segunda ronda",
                "used": has_round_one,
                "n_obs": sum(1 for p in problems if p["round"] == 1) if has_round_one else len(problems),
            }
        )
    precedents.sort(key=lambda p: (not p["used"], p["filed_on"]))
    rows, dropped = precedent_rows()

    return {
        "subject": {
            "expediente": SUBJECT_ID,
            "name": subject["NOMBRE_PROYECTO"],
            "comuna": subject["COMUNAS"],
            "instrument": subject["FORMA_PRESENTACION"],
            "filed_on": _date(subject["FECHA_PRESENTACION"]),
            "rated_on": _date(subject["FECHA_CALIFICACION"]),
            "lon": round(float(subject["NUEVO_X"]), 6),
            "lat": round(float(subject["NUEVO_Y"]), 6),
        },
        "funnel": [
            {"label": "centros de datos en el SEIA", "count": len(national)},
            {"label": "en la RM, presentados antes que ST5", "count": len(in_rm_before)},
            {"label": "con ICSARA analizado", "count": len(mined)},
            {"label": "con primer ICSARA", "count": len(round_one)},
        ],
        "precedents": precedents,
        "rows": rows,
        "dropped_rows": dropped,
    }


def main() -> None:
    result = funnel()
    write_json(scratch("funnel.json"), result)
    for step in result["funnel"]:
        print(f"{step['count']:>4}  {step['label']}")
    print(f"precedent rows kept: {len(result['rows'])}; dropped: {result['dropped_rows']}")


if __name__ == "__main__":
    main()
