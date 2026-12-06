"""The committed expediente artifacts and their reader.

The runtime reads JSON files under ``hif_similares/data``; it never touches the private data
submodule and never parses a PDF (ADR-0014). Artifacts carry no free-text sender and no
recipient: ``emisor_kind`` plus an allow-listed agency name only.
"""

import json
from dataclasses import dataclass
from datetime import date
from enum import StrEnum
from pathlib import Path
from typing import Any

from hif_similares.actors import EmisorKind
from hif_similares.themes import Theme


class Hito(StrEnum):
    PRESENTACION = "presentacion"
    ADMISION = "admision"
    PAC_INICIO = "pac_inicio"
    PAC_CIERRE = "pac_cierre"
    ICSARA_1 = "icsara_1"
    ADENDA_1 = "adenda_1"
    ICSARA_2 = "icsara_2"
    ADENDA_2 = "adenda_2"
    ICE = "ice"
    RCA = "rca"
    DESISTIMIENTO = "desistimiento"


class ExpedienteNotAvailableError(Exception):
    """No committed artifact exists for this expediente id."""


@dataclass(frozen=True)
class Actuacion:
    row: int
    doc_type: str
    date: date | None
    folio: str | None
    numero_oficial: str | None
    emisor_kind: EmisorKind
    agency: str | None
    hito: Hito | None


@dataclass(frozen=True)
class Problem:
    id: str
    round: int
    actuacion_row: int
    theme: Theme
    kind: str | None
    detectable: bool
    evidence_refs: tuple[str, ...]
    outcome: str | None
    summary: str
    agency: str | None


@dataclass(frozen=True)
class ExpedienteCoverage:
    rows: int
    rows_with_date: int
    senders_unclassified: int
    level: str
    missing: tuple[str, ...]


@dataclass(frozen=True)
class ProblemsCoverage:
    mined_rows: tuple[int, ...]
    not_mined_rows: tuple[int, ...]
    level: str
    note: str


@dataclass(frozen=True)
class ProblemsArtifact:
    """A committed problems artifact on its own (HIF-129).

    Some corpus expedientes have mined ICSARA problems committed but no expediente pack:
    they still cite expediente + actuación, so their problems enter the catalog even though
    the expediente itself is reported ``sin_expediente`` (HIF-148).
    """

    id: str
    problems: tuple[Problem, ...]
    coverage: ProblemsCoverage


@dataclass(frozen=True)
class Expediente:
    id: str
    source: str
    captured: str
    actuaciones: tuple[Actuacion, ...]
    hitos: dict[Hito, int]
    problems: tuple[Problem, ...]
    coverage: ExpedienteCoverage
    problems_coverage: ProblemsCoverage


DATA_DIR = Path(__file__).resolve().parent / "data"


def available_expedientes() -> tuple[str, ...]:
    """Expediente ids with a committed artifact, sorted ascending."""
    expedientes_dir = DATA_DIR / "expedientes"
    if not expedientes_dir.is_dir():
        return ()
    return tuple(sorted(p.stem for p in expedientes_dir.glob("*.json")))


def _actuacion_from_json(raw: dict[str, Any]) -> Actuacion:
    raw_date = raw["date"]
    raw_hito = raw["hito"]
    return Actuacion(
        row=int(raw["row"]),
        doc_type=str(raw["doc_type"]),
        date=date.fromisoformat(str(raw_date)) if raw_date is not None else None,
        folio=str(raw["folio"]) if raw["folio"] is not None else None,
        numero_oficial=str(raw["numero_oficial"]) if raw["numero_oficial"] is not None else None,
        emisor_kind=EmisorKind(raw["emisor_kind"]),
        agency=str(raw["agency"]) if raw["agency"] is not None else None,
        hito=Hito(raw_hito) if raw_hito is not None else None,
    )


def _problem_from_json(raw: dict[str, Any]) -> Problem:
    return Problem(
        id=str(raw["id"]),
        round=int(raw["round"]),
        actuacion_row=int(raw["actuacion_row"]),
        theme=Theme(raw["theme"]),
        kind=str(raw["kind"]) if raw["kind"] is not None else None,
        detectable=bool(raw["detectable"]),
        evidence_refs=tuple(raw["evidence_refs"]),
        outcome=str(raw["outcome"]) if raw["outcome"] is not None else None,
        summary=str(raw["summary"]),
        agency=str(raw["agency"]) if raw["agency"] is not None else None,
    )


def load_problems(expediente_id: str) -> ProblemsArtifact | None:
    """Load only the committed problems artifact, or None when no artifact exists.

    Unlike ``load_expediente`` this does not require the expediente pack (HIF-148).
    """
    problems_file = DATA_DIR / "problems" / f"{expediente_id}.json"
    if not problems_file.is_file():
        return None
    raw_problems = json.loads(problems_file.read_text(encoding="utf-8"))
    coverage_raw = raw_problems["problems_coverage"]
    return ProblemsArtifact(
        id=expediente_id,
        problems=tuple(_problem_from_json(p) for p in raw_problems["problems"]),
        coverage=ProblemsCoverage(
            mined_rows=tuple(coverage_raw["mined_rows"]),
            not_mined_rows=tuple(coverage_raw["not_mined_rows"]),
            level=str(coverage_raw["level"]),
            note=str(coverage_raw["note"]),
        ),
    )


def load_expediente(expediente_id: str) -> Expediente:
    """Load the committed artifact for ``expediente_id``, joining its two JSON files."""
    expediente_file = DATA_DIR / "expedientes" / f"{expediente_id}.json"
    artifact = load_problems(expediente_id)
    if not expediente_file.is_file() or artifact is None:
        raise ExpedienteNotAvailableError(expediente_id)

    raw_expediente = json.loads(expediente_file.read_text(encoding="utf-8"))

    actuaciones = tuple(_actuacion_from_json(a) for a in raw_expediente["actuaciones"])
    hitos = {Hito(key): int(value) for key, value in raw_expediente["hitos"].items()}
    coverage_raw = raw_expediente["coverage"]
    coverage = ExpedienteCoverage(
        rows=int(coverage_raw["rows"]),
        rows_with_date=int(coverage_raw["rows_with_date"]),
        senders_unclassified=int(coverage_raw["senders_unclassified"]),
        level=str(coverage_raw["level"]),
        missing=tuple(coverage_raw["missing"]),
    )

    return Expediente(
        id=str(raw_expediente["id"]),
        source=str(raw_expediente["source"]),
        captured=str(raw_expediente["captured"]),
        actuaciones=actuaciones,
        hitos=hitos,
        problems=artifact.problems,
        coverage=coverage,
        problems_coverage=artifact.coverage,
    )


def hito_date(expediente: Expediente, hito: Hito) -> date | None:
    """The date of the actuación that created the hito, or None when absent."""
    row = expediente.hitos.get(hito)
    if row is None:
        return None
    actuacion = next((a for a in expediente.actuaciones if a.row == row), None)
    return actuacion.date if actuacion is not None else None


def dias_entre(expediente: Expediente, start: Hito, end: Hito) -> int | None:
    """Calendar days between two hitos; None when either is missing, never 0 as a stand-in."""
    start_date = hito_date(expediente, start)
    end_date = hito_date(expediente, end)
    if start_date is None or end_date is None:
        return None
    return (end_date - start_date).days
