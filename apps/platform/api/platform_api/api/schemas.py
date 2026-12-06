"""Request and response models. These shape the OpenAPI schema the frontend types are generated from."""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from platform_api.api.similares_schemas import ExpedientePackOut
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


class CodedColumn(BaseModel):
    """A text column with few distinct values, sent once each: project ``i`` has ``values[codes[i]]``."""

    values: list[str] = Field(description="The distinct values, each once.")
    codes: list[int | None] = Field(description="Per project, an index into values; null when e-SEIA leaves it empty.")


class MapProjectsOut(BaseModel):
    """The projects of a map box as columns (HIF-247): the ``i``-th entry of every list is the ``i``-th project.

    One project group per entry, at its newest surveyed expediente inside the box. Columns rather than one
    object per project: the keys are not repeated 30k times and the national answer is a third the size and
    parses several times faster."""

    count: int = Field(description="How many projects; every per-project list has this length.")
    id: list[int] = Field(description="The group's id, as GET /api/projects/{project_id} takes it.")
    seia_id: list[int | None] = Field(
        description="The drawn expediente's e-SEIA id, as GET /api/expedientes/{seia_id} takes it; null for other origins."
    )
    name: list[str]
    lon: list[float] = Field(description="5 decimals (~1 m).")
    lat: list[float] = Field(description="5 decimals (~1 m).")
    filed_year: list[int | None] = Field(description="The year the expediente was filed; null when unknown.")
    instrument: CodedColumn
    listing_status: CodedColumn = Field(description="As e-SEIA states it; never inferred.")
    typology_name: CodedColumn
    comunas_text: CodedColumn = Field(description="The comunas as e-SEIA lists them.")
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


class ExpedienteRecordOut(BaseModel):
    """One actuación of the expediente as the database holds it: a proceeding or a document of one."""

    date: date | None
    kind: str = Field(description="The proceeding kind or the document type, as stored.")
    title: str
    url: str | None = Field(description="The e-SEIA document URL when the database has one.")


class ExpedienteFetchOut(BaseModel):
    """Where the on-demand fetch of the expediente's document index stands (HIF-228, ADR-0036)."""

    status: Literal["pending", "running", "done", "failed", "blocked", "stalled"] = Field(
        description="`stalled` is reported, never stored: still pending 5 minutes after it was requested while no worker has run anything for as long (HIF-253)."
    )
    documents_total: int | None
    documents_done: int
    error: str | None


class ExpedienteFichaOut(BaseModel):
    """One expediente for the ficha (HIF-51): its e-SEIA listing data, and its extracted
    document pack when the expediente was mined — `null` while it was not, never invented."""

    expediente: ExpedienteOut
    pack: ExpedientePackOut | None
    records: list[ExpedienteRecordOut] = Field(
        description="The expediente's proceedings and their documents from the database, oldest first, undated last."
    )
    fetch: ExpedienteFetchOut | None = Field(
        description="The on-demand fetch of the document index; null when none was queued (for example, a full queue)."
    )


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
    """One step requested on a case. The guard facts are the server's: derived from the case and its
    history, never sent by the client (judge review J-25). The one exception is ``declarations``: what
    the actor states with this step when the law makes that statement the fact, such as the titular's
    sworn absence of art. 11 effects with ``file_dia`` (ADR-0037); anything else declared is a 422."""

    event: Event
    actor: Actor
    idempotency_key: str = Field(min_length=1, max_length=200)
    declarations: list[str] = Field(default_factory=list, max_length=8)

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
    declarable: list[str] = Field(default_factory=list)
    """The missing guards this actor states with this step, in ``declarations`` (ADR-0037)."""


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
    forked: bool = Field(
        default=False,
        description="A simulation started from a step of a real expediente (POST /simulations), not a seeded demo; "
        "never the project's current simulation.",
    )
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


class SimulationIn(BaseModel):
    """Fork a real expediente (a replay case) after one of its steps into a new simulation."""

    replay_case_id: int = Field(ge=1, le=2**63 - 1)
    upto_seq: int = Field(ge=1, le=2**31 - 1, description="The replay's last step the simulation takes.")
    idempotency_key: str = Field(
        min_length=1,
        max_length=128,
        description="One per click intent (a UUID): a retry with the same key returns the first simulation.",
    )


class SimulationOut(BaseModel):
    """The new simulation case, at the replay's state after ``upto_seq``."""

    id: int
    state: State
    replay_case_id: int
    upto_seq: int


class SimulationRejectedOut(BaseModel):
    """The replay's step the kernel refuses on the fork, why (in Spanish) and the rule that says so."""

    step: int
    reason: str
    legal_source: str | None


class SpeechIn(BaseModel):
    """Text to read aloud. The character cap (``ELEVENLABS_MAX_CHARS``) is checked by the service."""

    # A generous bound so an oversized body is refused before the service; the real cap is the setting.
    text: str = Field(min_length=1, max_length=100_000)
    voice_id: str = Field(min_length=1, max_length=64, pattern=r"^[A-Za-z0-9_-]+$")
