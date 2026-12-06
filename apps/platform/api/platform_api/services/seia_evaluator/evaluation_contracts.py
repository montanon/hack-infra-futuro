"""Typed inputs and outputs of the SEIA evaluator, for round 1 (ICSARA) and round 2 (Adenda review).

Identifiers are English; ``Field`` descriptions are Spanish because the model reads them in the
output tool schemas. Names and enum values must match section 5 of SEIA_EVALUATOR_AGENT_DEFINITION.md.
"""

from datetime import date
from enum import StrEnum

from pydantic import BaseModel, Field


class Instrument(StrEnum):
    DIA = "DIA"
    EIA = "EIA"


class SeiaPhase(StrEnum):
    """SEIA phases [proposal, HIF-147 case-taxonomy investigation]. The agent runs only p2a and p2b."""

    P0_ENTRY = "p0"
    P1_ADMISSIBILITY = "p1"
    P1B_EARLY_TERMINATION = "p1b"
    P2A_ICSARA_ROUND_ONE = "p2a"
    P2B_ADENDA_REVIEW = "p2b"
    P2C_THIRD_ROUND = "p2c"
    P3_VERDICT = "p3"
    P3B_PAC_DECISION = "p3b"
    P4_APPEALS = "p4"


class SpecialNeed(StrEnum):
    """Special needs that select extra context packs [proposal]; triggers in the definition, section 10."""

    PAC = "pac"
    PCPI = "pcpi"
    PAS = "pas"
    WATER_CLIMATE = "water-climate"
    HERITAGE = "heritage"
    FUEL_GENERATORS = "fuel-generators"
    LAND_USE_MUNICIPAL = "land-use-municipal"
    BIODIVERSITY = "biodiversity"
    STAGED_EXECUTION = "staged-execution"
    FIELD_VISIT = "field-visit"


class ObservationCategory(StrEnum):
    # Mapped to the corpus gold taxonomy (seia/gold-st5-icsara1.md, `detect_kind`) for scoring.
    MISSING_INFORMATION = "dato_faltante"  # gold missing_mandatory
    ERRONEOUS_INFORMATION = "informacion_erronea"  # gold other: wrong, stale, leftover, unreadable
    INCONSISTENCY = "inconsistencia"  # gold internal_contradiction | cross_chapter_mismatch
    # gold expert_judgement: clarifications, extra detail, studies, voluntary commitments.
    CLARIFICATION_OR_STUDY = "aclaracion_o_estudio"
    INSUFFICIENT_ANSWER = "respuesta_insuficiente"  # round 2 only; gold round-2 unanswered_request


class Confidence(StrEnum):
    """How sure the model is that the SEA would make an observation; consensus keeps every ``alta`` one."""

    HIGH = "alta"
    MEDIUM = "media"
    LOW = "baja"


class FollowUpKind(StrEnum):
    # gold round2_outcome, plus items new in round 2.
    COMPLEMENT = "complementa"
    REFORMULATE = "reformula"
    REITERATE = "reitera"
    NEW = "nueva"


class RecommendedDecision(StrEnum):
    """The RCA outcomes (corpus seia/overview.md)."""

    FAVORABLE = "favorable"
    FAVORABLE_WITH_CONDITIONS = "favorable_con_condiciones"
    UNFAVORABLE = "desfavorable"


# ── Inputs ──────────────────────────────────────────────────────────────────────


class ProjectProfile(BaseModel):
    name: str = Field(min_length=1, description="Nombre del proyecto.")
    instrument: Instrument = Field(description="Instrumento de evaluación: DIA o EIA.")
    typology: str | None = Field(description="Letra de tipología del RSEIA art. 3 que gatilla el ingreso, p. ej. b.1.")
    regions: list[str] = Field(description="Regiones del proyecto.")
    comunas: list[str] = Field(description="Comunas del proyecto.")
    sea_office: str | None = Field(description="Oficina del SEA que evalúa (regional o Dirección Ejecutiva).")
    urban: bool | None = Field(default=None, description="Si el proyecto está dentro del límite urbano.")
    special_needs: list[SpecialNeed] = Field(default_factory=list, description="Necesidades especiales del proyecto.")
    regime: str | None = Field(default=None, description="Régimen normativo vigente al presentar.")
    expediente_id: str | None = Field(default=None, description="Id del expediente en e-SEIA.")
    filed_on: date | None = Field(default=None, description="Fecha de presentación.")


class FilingSection(BaseModel):
    chapter: str = Field(min_length=1, description="Capítulo o sección de la presentación.")
    text: str = Field(min_length=1, description="Contenido del capítulo.")


class RoundOneRequest(BaseModel):
    project: ProjectProfile
    filing: list[FilingSection] = Field(min_length=1, description="La DIA o el EIA, por capítulos.")


# ── Round 1 output ──────────────────────────────────────────────────────────────


class ObservationBase(BaseModel):
    chapter: str = Field(min_length=1, description="Capítulo del ICSARA, con el nombre genérico de la definición.")
    category: ObservationCategory = Field(description="Tipo de problema.")
    summary: str = Field(min_length=1, description="La observación, muy resumida, en la voz del SEA.")
    filing_reference: str | None = Field(
        default=None, description="Dónde está el problema en la presentación (capítulo, sección, tabla o anexo)."
    )
    legal_basis: str | None = Field(
        default=None, description="Fundamento legal, solo si es seguro, p. ej. RSEIA art. 14."
    )


class Observation(ObservationBase):
    number: int = Field(ge=1, description="Número de la observación, consecutivo de 1 a n.")
    confidence: Confidence = Field(
        default=Confidence.MEDIUM,
        description="Confianza en que el SEA haría esta observación: alta, media o baja (definición, sección 4).",
    )


class RoundOneEvaluation(BaseModel):
    summary: str = Field(description="Síntesis del ICSARA en dos o tres oraciones.")
    observations: list[Observation] = Field(description="Las observaciones del ICSARA.")


# ── Round 1 verification output ─────────────────────────────────────────────────


class ObservationVerdict(BaseModel):
    number: int = Field(ge=1, description="Número de la observación revisada.")
    supported: bool = Field(
        description="Verdadero si lo que la observación cita existe en la presentación y respalda lo que afirma."
    )
    reason: str = Field(min_length=1, description="Por qué, en una oración.")


class VerificationReport(BaseModel):
    verdicts: list[ObservationVerdict] = Field(description="Un veredicto por cada observación recibida.")


# ── Round 2 input ───────────────────────────────────────────────────────────────


class AdendaAnswer(BaseModel):
    observation_number: int = Field(ge=1, description="Número de la observación de la ronda 1 que responde.")
    answer: str = Field(min_length=1, description="La respuesta del Titular.")


class RoundTwoRequest(BaseModel):
    project: ProjectProfile
    icsara: list[Observation] = Field(min_length=1, description="Observaciones del ICSARA de la ronda 1.")
    adenda: list[AdendaAnswer] = Field(description="Respuestas de la Adenda.")
    corrected_sections: list[FilingSection] = Field(
        default_factory=list, description="Capítulos corregidos que acompañan la Adenda."
    )


# ── Round 2 output ──────────────────────────────────────────────────────────────


class FollowUpObservation(ObservationBase):
    number: str = Field(
        pattern=r"^\d+\.\d+$", description="Número N.M: N es el capítulo y M el orden dentro del capítulo."
    )
    follow_up: FollowUpKind = Field(description="Seguimiento respecto de la ronda 1.")
    parent_number: int | None = Field(
        default=None, description="Número de la observación de la ronda 1 a la que da seguimiento; se omite en nueva."
    )


class ComplementaryIcsaraProposal(BaseModel):
    summary: str = Field(description="Síntesis del ICSARA complementario en dos o tres oraciones.")
    observations: list[FollowUpObservation] = Field(min_length=1, description="Las observaciones pendientes.")


class VerdictProposal(BaseModel):
    decision: RecommendedDecision = Field(description="Recomendación para el ICE.")
    rationale: str = Field(min_length=1, description="Por qué se recomienda esta decisión.")
    conditions: list[str] = Field(
        default_factory=list, description="Condiciones propuestas; vacía salvo en favorable_con_condiciones."
    )


type RoundTwoEvaluation = ComplementaryIcsaraProposal | VerdictProposal
