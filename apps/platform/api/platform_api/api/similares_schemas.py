"""The similares report's response models (HIF-46), split out of ``schemas`` to keep it small."""

from __future__ import annotations

from datetime import date

from pydantic import BaseModel, ConfigDict

# ── Similares report (HIF-46) ──────────────────────────────────────────────────
# These mirror the frozen dataclasses of hif_similares one to one: same field names, same
# nullability. Dates serialize as ISO strings. Enums go out as their string values. The
# conversion lives in the services layer (services/similares.to_payload): the API layer
# never imports hif_similares (ADR 0003).


class ActuacionOut(BaseModel):
    row: int
    doc_type: str
    date: date | None
    folio: str | None
    numero_oficial: str | None
    emisor_kind: str
    agency: str | None
    hito: str | None


class ProblemOut(BaseModel):
    id: str
    round: int
    actuacion_row: int
    theme: str
    kind: str | None
    detectable: bool
    evidence_refs: list[str]
    outcome: str | None
    summary: str
    agency: str | None


class ExpedienteCoverageOut(BaseModel):
    rows: int
    rows_with_date: int
    senders_unclassified: int
    level: str
    missing: list[str]


class ProblemsCoverageOut(BaseModel):
    mined_rows: list[int]
    not_mined_rows: list[int]
    level: str
    note: str


# Named ExpedientePackOut, not ExpedienteOut: the projects API (HIF-81) already uses that name
# for one expediente as e-SEIA lists it. This one is the extracted document pack.
class ExpedientePackOut(BaseModel):
    id: str
    source: str
    captured: str
    actuaciones: list[ActuacionOut]
    hitos: dict[str, int]
    problems: list[ProblemOut]
    coverage: ExpedienteCoverageOut
    problems_coverage: ProblemsCoverageOut


class SimilarOut(BaseModel):
    id_expediente: str
    # Inventory identity, null when the inventory row is missing or lacks the field.
    name: str | None = None
    titular: str | None = None
    typology_name: str | None = None
    presented_year: int | None = None
    score: int
    reasons: list[str]
    expediente_coverage: str
    # None only when the inventory row itself carries no listing status.
    estado: str | None
    # The inventory row's surveyed point; null when the row has no surveyed location.
    lon: float | None
    lat: float | None
    expediente: ExpedientePackOut | None


class CitationOut(BaseModel):
    expediente: str
    actuacion_row: int
    problem_id: str | None


class HitoDateOut(BaseModel):
    """One expediente's date for a hito. An object, not a pair: JSON array tuples confuse clients."""

    expediente: str
    date: date


class UnifiedHitoOut(BaseModel):
    hito: str
    n: int
    dates: list[HitoDateOut]
    mediana_dias_desde_presentacion: int | None
    nota: str


class CatalogEntryOut(BaseModel):
    theme: str
    kind: str | None
    n_expedientes: int
    n_problems: int
    citations: list[CitationOut]


class CitedNumberOut(BaseModel):
    value: float
    citations: list[CitationOut]


class OutcomePrevalenceOut(BaseModel):
    """How often the similars reached an outcome class, with the expediente ids behind the fraction."""

    model_config = ConfigDict(from_attributes=True)

    label: str
    fraction: float
    citations: list[str]


class PredictionOut(BaseModel):
    dias_hasta_rca: CitedNumberOut | None
    icsara_rounds: CitedNumberOut | None
    problemas_esperados: list[CatalogEntryOut]
    outcome_prevalence: list[OutcomePrevalenceOut]
    note: str


class CoverageOut(BaseModel):
    stage: int
    widened: list[str]
    considered: int
    sin_expediente: list[str]
    sin_problemas: list[str]
    nota: str


class SimilaresResultOut(BaseModel):
    similars: list[SimilarOut]
    timeline: list[UnifiedHitoOut]
    catalog: list[CatalogEntryOut]
    prediction: PredictionOut
    coverage: CoverageOut
