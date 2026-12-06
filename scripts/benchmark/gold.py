"""Load the gold observations a checker is scored against.

A gold CSV has one row per authority observation, with `obs_id`, `label` and `evidence_ref`
(semicolon-separated locators such as `dia-cap1#1.5.1`). Only rows labelled
`pre_filing_detectable` are gold: the others needed expert judgement, so no checker reading
the filed DIA is expected to raise them.
"""

import csv
from dataclasses import dataclass
from pathlib import Path

GOLD_DIR = Path(__file__).resolve().parents[2] / ".agents" / "skills" / "corpus" / "seia" / "gold"
GOLD_ST5_ICSARA1 = GOLD_DIR / "st5-icsara1.csv"
DETECTABLE = "pre_filing_detectable"
REQUIRED = ("evidence_ref", "label", "obs_id")


class GoldFormatError(ValueError):
    """The gold CSV lacks a column the scorer needs."""


@dataclass(frozen=True)
class GoldObservation:
    obs_id: str
    detect_kind: str
    refs: tuple[str, ...]


def split_refs(field: str) -> tuple[str, ...]:
    return tuple(ref.strip() for ref in field.split(";") if ref.strip())


def load_gold(path: Path) -> list[GoldObservation]:
    with path.open(encoding="utf-8", newline="") as handle:
        reader = csv.DictReader(handle)
        missing = sorted(set(REQUIRED) - set(reader.fieldnames or ()))
        if missing:
            raise GoldFormatError(f"{path}: missing columns {', '.join(missing)}")
        rows = list(reader)
    return [
        GoldObservation(row["obs_id"], row.get("detect_kind") or "", split_refs(row.get("evidence_ref") or ""))
        for row in rows
        if row.get("label") == DETECTABLE
    ]
