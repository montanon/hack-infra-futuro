"""The committed expediente artifacts and their reader.

The runtime reads JSON files under ``hif_similares/data``; it never touches the private data
submodule and never parses a PDF (ADR-0014). Artifacts carry no free-text sender and no
recipient: ``emisor_kind`` plus an allow-listed agency name only.
"""

from dataclasses import dataclass
from datetime import date
from enum import StrEnum
from pathlib import Path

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


def load_expediente(expediente_id: str) -> Expediente:
    """Stub until the expediente-pack task implements artifact loading."""
    raise ExpedienteNotAvailableError(expediente_id)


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
