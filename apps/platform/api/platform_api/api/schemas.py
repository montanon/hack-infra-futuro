"""Request and response models. These shape the OpenAPI schema the frontend types are generated from."""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from platform_api.services.seia_fsm_gen import Actor, Event, State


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


# ── Projects (HIF-81) ──────────────────────────────────────────────────────────


class ExpedienteSummary(BaseModel):
    """One expediente as e-SEIA lists it; ``seia_id`` is absent only for expedientes from other origins."""

    model_config = ConfigDict(from_attributes=True)

    seia_id: int | None
    name: str
    instrument: str | None
    listing_status: str | None
    filed_on: date | None
    url: str | None


class NearbyProjectOut(BaseModel):
    id: int
    name: str
    distance_m: float = Field(description="Metres from the point to the project's nearest surveyed expediente.")
    lon: float
    lat: float
    expediente: ExpedienteSummary = Field(description="The nearest expediente, the one the distance is to.")


class MapProjectOut(BaseModel):
    """One project group on the map, at its newest surveyed expediente inside the box."""

    id: int = Field(description="The group's id, as GET /api/projects/{project_id} takes it.")
    name: str
    lon: float
    lat: float
    instrument: str | None
    listing_status: str | None = Field(description="As e-SEIA states it; never inferred.")
    typology_name: str | None
    comunas_text: str | None = Field(description="The comunas as e-SEIA lists them.")
    filed_on: date | None


class MapProjectsOut(BaseModel):
    projects: list[MapProjectOut]
    truncated: bool = Field(description="True when more projects are in the box than the limit returned.")
    offshore: int = Field(
        description="Projects with a point in the box that lies off Chile's territory (HIF-70's rule) and none drawn."
    )


class ExpedienteOut(ExpedienteSummary):
    titular_name: str | None
    qualified_on: date | None
    investment_usd: Decimal | None
    typology_letter: str | None
    typology_name: str | None
    region_label: str | None = Field(description="As e-SEIA states it, such as 'Interregional'.")
    location_quality: str = Field(
        description="surveyed, placeholder (a whole-degree stand-in), offshore (off Chile's territory, HIF-70's rule) or missing."
    )
    lon: float | None = Field(description="Set only for a surveyed point.")
    lat: float | None = Field(description="Set only for a surveyed point.")


class RegionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    code: int
    name: str
    roman: str


class ComunaOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    cut: str
    name: str
    region_code: int


class ProjectOut(BaseModel):
    id: int
    name: str
    expedientes: list[ExpedienteOut] = Field(description="Newest filing first.")
    comunas: list[ComunaOut] = Field(description="The comunas its expedientes list, by CUT.")
    regions: list[RegionOut] = Field(description="The regions of those comunas, by code.")


# ── Authentication (ADR-0029) ──────────────────────────────────────────────────


class MeOut(BaseModel):
    """The signed-in caller. ``email`` is verified by Cognito (or the dev user's, in dev mode)."""

    model_config = ConfigDict(from_attributes=True)

    sub: str
    username: str
    email: str
    groups: list[str]
    scopes: list[str]
    mode: Literal["dev", "cognito"]


class CognitoAuthConfig(BaseModel):
    """Sign in through this Cognito user pool's managed login, authorization code + PKCE."""

    mode: Literal["cognito"]
    region: str
    user_pool_id: str
    client_id: str
    domain: str


class DevAuthConfig(BaseModel):
    """Dev mode: no sign-in, every request is this user."""

    mode: Literal["dev"]
    email: str


class DisabledAuthConfig(BaseModel):
    """Authentication is off: reads work, writes answer 503."""

    mode: Literal["disabled"]


AuthConfigOut = Annotated[CognitoAuthConfig | DevAuthConfig | DisabledAuthConfig, Field(discriminator="mode")]


class CaseEventIn(BaseModel):
    """One step requested on a case. ``facts`` add to the case's standing guard facts for this step."""

    event: Event
    actor: Actor
    idempotency_key: str = Field(min_length=1, max_length=200)
    facts: list[str] = Field(default_factory=list, max_length=50)

    @field_validator("actor")
    @classmethod
    def _not_a_system_actor(cls, actor: Actor) -> Actor:
        if actor is Actor.CLOCK:
            raise ValueError("clock is system-only and cannot be sent in a request")
        return actor


class CaseEventOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    seq: int
    kind: str
    event: str | None
    actor: str | None
    from_state: str
    to_state: str | None
    legal_source: str | None
    guards: list[str]
    inferred: bool
    kernel_sha256: str
    occurred_at: datetime | None  # the step's legal time when a record gives it (a replayed document's date)
    recorded_at: datetime


class EnabledEventOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    event: Event
    to_state: State
    legal_source: str
    missing_guards: list[str]
    inferred: bool


class CaseOut(BaseModel):
    id: int
    state: State
    mode: str  # replay, live or simulation: a simulation is a demo run, not the real expediente
    version: int
    facts: list[str]
    kernel_sha256: str
    history: list[CaseEventOut]
    enabled: list[EnabledEventOut]


class CaseProjectOut(BaseModel):
    id: int
    name: str


class CaseSummaryOut(BaseModel):
    """One row of a role's case list. ``last_step_at`` is when the case entered its state."""

    id: int
    state: State
    mode: str
    version: int
    project: CaseProjectOut
    seia_id: int | None  # the expediente's e-SEIA id; none for a case owned by a project (a draft)
    last_step_at: datetime
    imported: bool  # opened at its state from the SEIA snapshot, with no replayed steps
    next_deadline: date | None = Field(
        default=None,
        description="Last day of the earliest open participation window, in Chile; live and simulation cases only.",
    )
    business_days_left: int | None = Field(
        default=None, description="Días hábiles after today up to next_deadline (0 on that day), per the legal clock."
    )


class StepRejectedOut(BaseModel):
    """Why the kernel refuses the step, and the rule that says so (null: no rule has this event here)."""

    reason: str
    legal_source: str | None


class SpeechIn(BaseModel):
    """Text to read aloud. The character cap (``ELEVENLABS_MAX_CHARS``) is checked by the service."""

    # A generous bound so an oversized body is refused before the service; the real cap is the setting.
    text: str = Field(min_length=1, max_length=100_000)
    voice_id: str = Field(min_length=1, max_length=64, pattern=r"^[A-Za-z0-9_-]+$")
