"""Request and response models. These shape the OpenAPI schema the frontend types are generated from."""

from __future__ import annotations

from datetime import date, datetime

from pydantic import BaseModel, ConfigDict, Field

from hif_similares.expediente import Expediente
from hif_similares.service import SimilaresResult
from hif_similares.unify import CatalogEntry, Citation, UnifiedHito


class ItemCreate(BaseModel):
    # Trim before the length check, so what is validated is what is stored.
    model_config = ConfigDict(str_strip_whitespace=True)

    name: str = Field(min_length=1, max_length=200)


class ItemOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    created_at: datetime


class Health(BaseModel):
    status: str
    database: str


# ── Similares report (HIF-46) ──────────────────────────────────────────────────
# These mirror the frozen dataclasses of hif_similares one to one: same field names, same
# nullability. Dates serialize as ISO strings. Enums go out as their string values.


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


class ExpedienteOut(BaseModel):
    id: str
    source: str
    captured: str
    actuaciones: list[ActuacionOut]
    hitos: dict[str, int]
    problems: list[ProblemOut]
    coverage: ExpedienteCoverageOut
    problems_coverage: ProblemsCoverageOut

    @classmethod
    def from_expediente(cls, expediente: Expediente) -> ExpedienteOut:
        return cls(
            id=expediente.id,
            source=expediente.source,
            captured=expediente.captured,
            actuaciones=[
                ActuacionOut(
                    row=a.row,
                    doc_type=a.doc_type,
                    date=a.date,
                    folio=a.folio,
                    numero_oficial=a.numero_oficial,
                    emisor_kind=str(a.emisor_kind),
                    agency=a.agency,
                    hito=str(a.hito) if a.hito is not None else None,
                )
                for a in expediente.actuaciones
            ],
            hitos={str(hito): row for hito, row in expediente.hitos.items()},
            problems=[
                ProblemOut(
                    id=p.id,
                    round=p.round,
                    actuacion_row=p.actuacion_row,
                    theme=str(p.theme),
                    kind=p.kind,
                    detectable=p.detectable,
                    evidence_refs=list(p.evidence_refs),
                    outcome=p.outcome,
                    summary=p.summary,
                    agency=p.agency,
                )
                for p in expediente.problems
            ],
            coverage=ExpedienteCoverageOut(
                rows=expediente.coverage.rows,
                rows_with_date=expediente.coverage.rows_with_date,
                senders_unclassified=expediente.coverage.senders_unclassified,
                level=expediente.coverage.level,
                missing=list(expediente.coverage.missing),
            ),
            problems_coverage=ProblemsCoverageOut(
                mined_rows=list(expediente.problems_coverage.mined_rows),
                not_mined_rows=list(expediente.problems_coverage.not_mined_rows),
                level=expediente.problems_coverage.level,
                note=expediente.problems_coverage.note,
            ),
        )


class SimilarOut(BaseModel):
    id_expediente: str
    score: int
    reasons: list[str]
    expediente_coverage: str
    expediente: ExpedienteOut | None


class CitationOut(BaseModel):
    expediente: str
    actuacion_row: int
    problem_id: str | None

    @classmethod
    def from_citation(cls, citation: Citation) -> CitationOut:
        return cls(
            expediente=citation.expediente,
            actuacion_row=citation.actuacion_row,
            problem_id=citation.problem_id,
        )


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

    @classmethod
    def from_unified_hito(cls, entry: UnifiedHito) -> UnifiedHitoOut:
        return cls(
            hito=str(entry.hito),
            n=entry.n,
            dates=[HitoDateOut(expediente=expediente_id, date=day) for expediente_id, day in entry.dates],
            mediana_dias_desde_presentacion=entry.mediana_dias_desde_presentacion,
            nota=entry.nota,
        )


class CatalogEntryOut(BaseModel):
    theme: str
    kind: str | None
    n_expedientes: int
    n_problems: int
    citations: list[CitationOut]

    @classmethod
    def from_catalog_entry(cls, entry: CatalogEntry) -> CatalogEntryOut:
        return cls(
            theme=str(entry.theme),
            kind=entry.kind,
            n_expedientes=entry.n_expedientes,
            n_problems=entry.n_problems,
            citations=[CitationOut.from_citation(c) for c in entry.citations],
        )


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

    @classmethod
    def from_result(cls, result: SimilaresResult) -> SimilaresResultOut:
        prediction = result.prediction
        coverage = result.coverage
        return cls(
            similars=[
                SimilarOut(
                    id_expediente=s.scored.id_expediente,
                    score=s.scored.score,
                    reasons=list(s.scored.reasons),
                    expediente_coverage=s.expediente_coverage,
                    expediente=ExpedienteOut.from_expediente(s.expediente) if s.expediente is not None else None,
                )
                for s in result.similars
            ],
            timeline=[UnifiedHitoOut.from_unified_hito(entry) for entry in result.timeline],
            catalog=[CatalogEntryOut.from_catalog_entry(entry) for entry in result.catalog],
            prediction=PredictionOut(
                dias_hasta_rca=(
                    CitedNumberOut(
                        value=prediction.dias_hasta_rca.value,
                        citations=[CitationOut.from_citation(c) for c in prediction.dias_hasta_rca.citations],
                    )
                    if prediction.dias_hasta_rca is not None
                    else None
                ),
                icsara_rounds=(
                    CitedNumberOut(
                        value=prediction.icsara_rounds.value,
                        citations=[CitationOut.from_citation(c) for c in prediction.icsara_rounds.citations],
                    )
                    if prediction.icsara_rounds is not None
                    else None
                ),
                problemas_esperados=[CatalogEntryOut.from_catalog_entry(e) for e in prediction.problemas_esperados],
                outcome_prevalence=[
                    # Validate by attributes (like ItemOut): the in-branch stub still types these
                    # as pairs, while the corrected contract is a dataclass with
                    # label/fraction/citations.
                    OutcomePrevalenceOut.model_validate(entry)
                    for entry in prediction.outcome_prevalence
                ],
                note=prediction.note,
            ),
            coverage=CoverageOut(
                stage=coverage.stage,
                widened=list(coverage.widened),
                considered=coverage.considered,
                sin_expediente=list(coverage.sin_expediente),
                sin_problemas=list(coverage.sin_problemas),
                nota=coverage.nota,
            ),
        )
