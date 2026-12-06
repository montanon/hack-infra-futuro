"""Build the committed expediente artifacts from the private SEIA corpus (HIF-37, ADR-0014).

Reads the manifest files under ``<SEIA_DATA_DIR>/manifests`` and the publicly-committed gold
labels under ``.agents/skills/corpus/seia/gold`` and writes two JSON files per benchmark
expediente under ``hif_similares/data``: ``expedientes/<id>.json`` (the actuaciones and hitos)
and ``problems/<id>.json`` (the mined ICSARA problems, when any are mined for that expediente).

Without the private manifests this writes nothing and returns 0 (ADR-0014): that is the expected
outcome in CI and for anyone without access to the private repository, not an error.
"""

import csv
import json
import os
import re
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from hif_similares.actors import EmisorKind, classify_emisor
from hif_similares.expediente import Hito
from hif_similares.themes import THEME_BY_ICSARA_CHAPTER, THEME_BY_ICSARA_CHAPTER_NUMBER, Theme

_MIN_MANIFEST_FIELDS = 7

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_DATA_DIR = Path("data/seia")
GOLD_DIR = ROOT / ".agents" / "skills" / "corpus" / "seia" / "gold"

SOURCE = "montanon/seia-benchmark-data (private submodule, ADR-0014)"
CAPTURED = "2026-12-05"

# Benchmark expedientes (HIF-37 plan): id -> (main manifest stem, optional recursos stem).
BENCHMARK_MANIFESTS: dict[str, tuple[str, str | None]] = {
    "2143763121": ("2143763121", "2143763121-recursos"),
    "2152236746": ("2152236746", None),
    "2161802015": ("2161802015", None),
}

NOT_MINED_NOTE = (
    "No gold labels were mined for this expediente's ICSARA rounds (ADR-0014 keeps the raw "
    "SEIA documents private; only the ST5 benchmark case has published gold labels)."
)


@dataclass(frozen=True)
class RawRow:
    row: int
    numero_oficial: str | None
    folio: str | None
    doc_type: str
    sender: str | None
    dt: datetime | None


def _clean(value: str) -> str | None:
    value = value.strip()
    return value or None


def _parse_manifest_line(line: str) -> RawRow | None:
    """Parse one ``¦``-separated manifest row; ``None`` for section headers and blank lines."""
    line = line.rstrip("\n")
    if not line.strip() or line.lstrip().startswith("#"):
        return None
    fields = line.split("¦")
    if len(fields) < _MIN_MANIFEST_FIELDS:
        return None
    row = int(fields[0].strip())
    numero_oficial = _clean(fields[1])
    folio = _clean(fields[2])
    doc_type = fields[3].strip()
    sender = _clean(fields[4])
    dt_text = fields[6].strip()
    dt = datetime.strptime(dt_text, "%d/%m/%Y %H:%M:%S").replace(tzinfo=UTC) if dt_text else None
    return RawRow(row=row, numero_oficial=numero_oficial, folio=folio, doc_type=doc_type, sender=sender, dt=dt)


def _load_manifest(path: Path) -> list[RawRow]:
    rows = []
    for line in path.read_text(encoding="utf-8").splitlines():
        parsed = _parse_manifest_line(line)
        if parsed is not None:
            rows.append(parsed)
    return rows


def _load_actuaciones(data_dir: Path, main_stem: str, recursos_stem: str | None) -> list[RawRow]:
    """Load one expediente's rows, merging a recursos manifest and renumbering by date.

    The main manifest's own row numbers are a chronological, per-document sequence already
    (ADR-0014's source data), so they are kept as-is when there is no recursos file. A recursos
    manifest restarts its row numbers at 1 for every appeal it lists, so rows are merged with the
    main manifest and renumbered 1..N in date order instead.
    """
    main_rows = _load_manifest(data_dir / "manifests" / f"{main_stem}.txt")
    if recursos_stem is None:
        return main_rows
    recurso_rows = _load_manifest(data_dir / "manifests" / f"{recursos_stem}.txt")
    merged = sorted(main_rows + recurso_rows, key=lambda r: (r.dt or datetime.min.replace(tzinfo=UTC), r.row))
    return [
        RawRow(row=index, numero_oficial=r.numero_oficial, folio=r.folio, doc_type=r.doc_type, sender=r.sender, dt=r.dt)
        for index, r in enumerate(merged, start=1)
    ]


def _actuacion_payload(row: RawRow) -> dict[str, Any]:
    emisor_kind, agency = classify_emisor(row.sender) if row.sender is not None else (EmisorKind.UNKNOWN, None)
    return {
        "row": row.row,
        "doc_type": row.doc_type,
        "date": row.dt.date().isoformat() if row.dt is not None else None,
        "folio": row.folio,
        "numero_oficial": row.numero_oficial,
        "emisor_kind": emisor_kind.value,
        "agency": agency,
        "hito": None,  # filled in by _detect_hitos
    }


def _detect_hitos(rows: list[RawRow]) -> dict[Hito, int]:
    hitos: dict[Hito, int] = {}

    def first(predicate: Callable[[RawRow], bool]) -> int | None:
        matches = [r for r in rows if predicate(r)]
        return matches[0].row if matches else None

    presentacion = first(lambda r: r.doc_type.startswith("Declaración de impacto ambiental"))
    if presentacion is not None:
        hitos[Hito.PRESENTACION] = presentacion

    admision = first(lambda r: r.doc_type.startswith("Resolución de Admisibilidad"))
    if admision is not None:
        hitos[Hito.ADMISION] = admision

    icsaras = sorted(
        (r for r in rows if r.doc_type.startswith("Informe consolidado") and "aclaraciones" in r.doc_type),
        key=lambda r: (r.dt or datetime.min.replace(tzinfo=UTC), r.row),
    )
    if icsaras:
        hitos[Hito.ICSARA_1] = icsaras[0].row
        if len(icsaras) > 1:
            hitos[Hito.ICSARA_2] = icsaras[1].row

    rca = first(lambda r: r.doc_type.startswith("Resolución de Calificación Ambiental"))
    if rca is not None:
        hitos[Hito.RCA] = rca

    desistimiento = first(lambda r: r.doc_type.startswith("Resolución de desistimiento"))
    if desistimiento is not None:
        hitos[Hito.DESISTIMIENTO] = desistimiento

    return hitos


def _build_expediente_payload(expediente_id: str, rows: list[RawRow]) -> dict[str, Any]:
    hitos = _detect_hitos(rows)
    actuaciones = [_actuacion_payload(r) for r in rows]
    for actuacion in actuaciones:
        for hito, row in hitos.items():
            if actuacion["row"] == row:
                actuacion["hito"] = hito.value
    rows_with_date = sum(1 for r in rows if r.dt is not None)
    senders_unclassified = sum(1 for a in actuaciones if a["emisor_kind"] == EmisorKind.UNKNOWN.value)
    return {
        "id": expediente_id,
        "source": SOURCE,
        "captured": CAPTURED,
        "actuaciones": actuaciones,
        "hitos": {hito.value: row for hito, row in hitos.items()},
        "coverage": {
            "rows": len(rows),
            "rows_with_date": rows_with_date,
            "senders_unclassified": senders_unclassified,
            "level": "full" if rows_with_date == len(rows) else "partial",
            "missing": (),
        },
    }


_CHAPTER_NUMBER_RE = re.compile(r"^R\d+-C(\d+)-")


def _theme_for_round2_row(row: dict[str, str], by_obs_id: dict[str, dict[str, str]]) -> Theme:
    parent = row.get("parent_obs_id") or ""
    parent_row = by_obs_id.get(parent)
    if parent_row is not None:
        return THEME_BY_ICSARA_CHAPTER[parent_row["dia_chapter"]]
    match = _CHAPTER_NUMBER_RE.match(row["obs_id"])
    if match is None:
        raise ValueError(f"cannot infer an ICSARA chapter for round-2 row {row['obs_id']!r}")
    return THEME_BY_ICSARA_CHAPTER_NUMBER[int(match.group(1))]


def _load_gold_csv(name: str) -> list[dict[str, str]]:
    with (GOLD_DIR / name).open(encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def _build_st5_problems(hitos: dict[Hito, int]) -> list[dict[str, Any]]:
    """Mined ICSARA problems for ST5 (2161802015) only; see gold-st5-icsara1.md."""
    round1_rows = _load_gold_csv("st5-icsara1.csv")
    round2_rows = _load_gold_csv("st5-icsara2.csv")
    by_obs_id = {row["obs_id"]: row for row in round1_rows}

    icsara1_row = hitos[Hito.ICSARA_1]
    icsara2_row = hitos[Hito.ICSARA_2]

    round1_problems = [
        {
            "id": row["obs_id"],
            "round": 1,
            "actuacion_row": icsara1_row,
            "theme": THEME_BY_ICSARA_CHAPTER[row["dia_chapter"]].value,
            "kind": row["detect_kind"] or None,
            "detectable": row["label"] == "pre_filing_detectable",
            "evidence_refs": [ref for ref in row["evidence_ref"].split(";") if ref],
            "outcome": row["round2_outcome"] or None,
            "summary": row["notes"],
            "agency": row["agency_attributed"] or None,
        }
        for row in round1_rows
    ]

    round2_problems = [
        {
            "id": row["obs_id"],
            "round": 2,
            "actuacion_row": icsara2_row,
            "theme": _theme_for_round2_row(row, by_obs_id).value,
            "kind": row["detect_kind"] or None,
            "detectable": row["label"] == "pre_filing_detectable",
            "evidence_refs": [ref for ref in row["evidence_ref"].split(";") if ref],
            "outcome": row["round2_outcome"] or None,
            "summary": row["notes"],
            "agency": None,
        }
        for row in round2_rows
    ]

    return [*round1_problems, *round2_problems]


def _not_mined_rows(actuaciones: list[dict[str, Any]]) -> tuple[int, ...]:
    return tuple(
        a["row"] for a in actuaciones if "ICSARA" in str(a["doc_type"]) or "Informe consolidado" in str(a["doc_type"])
    )


def _build_problems_payload(expediente_id: str, expediente_payload: dict[str, Any]) -> dict[str, Any]:
    actuaciones: list[dict[str, Any]] = expediente_payload["actuaciones"]
    hitos_raw: dict[str, int] = expediente_payload["hitos"]
    if expediente_id == "2161802015":
        hitos = {Hito(key): row for key, row in hitos_raw.items()}
        problems = _build_st5_problems(hitos)
        mined_rows = tuple(sorted({p["actuacion_row"] for p in problems}))
        return {
            "problems": problems,
            "problems_coverage": {
                "mined_rows": mined_rows,
                "not_mined_rows": (),
                "level": "full",
                "note": "Gold labels mined from the public ICSARA observation CSVs (gold-st5-icsara1.md).",
            },
        }
    return {
        "problems": [],
        "problems_coverage": {
            "mined_rows": (),
            "not_mined_rows": _not_mined_rows(actuaciones),
            "level": "none",
            "note": NOT_MINED_NOTE + " See ADR-0014.",
        },
    }


def resolve_data_dir() -> Path:
    """Return the configured SEIA data directory, ``data/seia`` by default."""
    return Path(os.environ.get("SEIA_DATA_DIR", str(ROOT / DEFAULT_DATA_DIR)))


def build_all(out_dir: Path) -> int:
    """Write the expediente artifacts into ``out_dir``; 0 on success or clean skip, 1 on error."""
    data_dir = resolve_data_dir()
    if not (data_dir / "manifests").is_dir():
        print(f"expediente-pack: no manifests under {data_dir}; nothing written (ADR-0014)")
        return 0

    expedientes_dir = out_dir / "expedientes"
    problems_dir = out_dir / "problems"
    expedientes_dir.mkdir(parents=True, exist_ok=True)
    problems_dir.mkdir(parents=True, exist_ok=True)

    for expediente_id, (main_stem, recursos_stem) in BENCHMARK_MANIFESTS.items():
        rows = _load_actuaciones(data_dir, main_stem, recursos_stem)
        expediente_payload = _build_expediente_payload(expediente_id, rows)
        problems_payload = _build_problems_payload(expediente_id, expediente_payload)
        (expedientes_dir / f"{expediente_id}.json").write_text(
            json.dumps(expediente_payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
        (problems_dir / f"{expediente_id}.json").write_text(
            json.dumps(problems_payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )

    print(f"expediente-pack: wrote {len(BENCHMARK_MANIFESTS)} expedientes to {out_dir}")
    return 0
