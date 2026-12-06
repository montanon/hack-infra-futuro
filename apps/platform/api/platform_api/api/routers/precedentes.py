"""Live review of one DIA chapter field against a comparable project's first ICSARA (HIF-246)."""

from typing import Annotated, Literal

from fastapi import APIRouter, HTTPException, status
from pydantic import BaseModel, Field, field_validator

from hif_similares.themes import Theme
from platform_api.api.auth import CallerDep
from platform_api.api.deps import UNAUTHENTICATED, ReadDep
from platform_api.api.llm import VelumClientDep
from platform_api.services import auth, precedent_field_review
from platform_api.services.precedent_field_review import (
    CoverageStatus,
    NoFindingsReason,
    NoUsableFindingsError,
    ProjectContext,
)

router = APIRouter(tags=["precedentes"])
MAX_FIELD_TEXT = 8_000

# The 11 ICSARA chapters; the frontend's ThemeId.
ThemeId = Literal[
    "descripcion_proyecto",
    "normativa",
    "pas",
    "art11",
    "contingencias",
    "ficha_resumen",
    "pladeco",
    "planes_regionales",
    "compatibilidad_territorial",
    "compromisos_voluntarios",
    "otras",
]


class FieldReviewIn(BaseModel):
    theme: ThemeId
    text: Annotated[str, Field(min_length=1, max_length=MAX_FIELD_TEXT)]
    tipologia: Annotated[str | None, Field(min_length=1, max_length=20)] = None
    comuna: Annotated[str | None, Field(max_length=120)] = None
    region: Annotated[str | None, Field(max_length=60)] = None
    instrumento: Literal["DIA", "EIA"] | None = None
    lon: Annotated[float | None, Field(ge=-180, le=180)] = None
    lat: Annotated[float | None, Field(ge=-90, le=90)] = None
    exclude_expediente: Annotated[str | None, Field(pattern=r"^\d{1,20}$")] = None

    @field_validator("text")
    @classmethod
    def _not_blank(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("El texto no puede estar vacío")
        return value


class PrecedentRefOut(BaseModel):
    expediente: str
    project: str
    problem_id: str
    quote: str = Field(description="The SEA's request as mined (may be truncated).")


class FieldFindingOut(BaseModel):
    id: str
    theme: ThemeId
    status: CoverageStatus
    advice: str = Field(description="A generalised observation for the titular, in Spanish (never a question).")
    where: str | None = Field(description="A quote of the titular's text where it is treated; null if not found.")
    precedent: PrecedentRefOut
    weight: int = Field(description="The precedent's rows in this theme.")


class FieldReviewOut(BaseModel):
    findings: list[FieldFindingOut]
    model: str | None = Field(description="The model that reviewed the text; null when none was called.")
    reason: NoFindingsReason | None = Field(
        description='"sin_precedentes" when the precedent has no rows for the theme (no model call); null otherwise.'
    )


@router.post(
    "/precedentes/revision-campo",
    operation_id="reviewPrecedentField",
    responses={
        **UNAUTHENTICATED,
        502: {"description": "The language model failed, or returned no usable observation"},
        503: {"description": "The language model is not configured, unavailable or too slow"},
    },
)
async def review_field(
    body: FieldReviewIn,
    caller: CallerDep,
    client: VelumClientDep,
    session: ReadDep,
) -> FieldReviewOut:
    """What the SEA asked a comparable project in this chapter, and whether the text answers it.

    Empty findings with ``reason="sin_precedentes"`` when no comparable precedent has rows for the
    theme (no model is called then); a model answer with no usable observation is a 502, never an
    empty review."""
    if not auth.may_act_as(caller, "titular"):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Solo el titular puede revisar un capítulo contra precedentes",
        )
    project = (
        ProjectContext(
            tipologia=body.tipologia,
            comuna=body.comuna,
            region=body.region,
            via=body.instrumento,
            lon=body.lon,
            lat=body.lat,
            exclude_expediente=body.exclude_expediente,
        )
        if body.tipologia is not None
        else None
    )
    try:
        review = await precedent_field_review.review_field(
            Theme(body.theme),
            body.text,
            client,
            session=session,
            project=project,
        )
    except NoUsableFindingsError as exc:
        raise HTTPException(status.HTTP_502_BAD_GATEWAY, "El agente no devolvió observaciones utilizables") from exc
    return FieldReviewOut(
        model=review.model,
        reason=review.reason,
        findings=[
            FieldFindingOut(
                id=f.id,
                theme=body.theme,
                status=f.status,
                advice=f.advice,
                where=f.where,
                precedent=PrecedentRefOut(
                    expediente=f.expediente, project=f.project, problem_id=f.problem_id, quote=f.quote
                ),
                weight=f.weight,
            )
            for f in review.findings
        ],
    )
