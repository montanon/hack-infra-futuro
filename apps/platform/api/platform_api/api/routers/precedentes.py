"""Live review of one DIA chapter field against a comparable project's first ICSARA (HIF-246)."""

from typing import Annotated, Literal

from fastapi import APIRouter
from pydantic import BaseModel, Field

from hif_similares.themes import Theme
from platform_api.api.auth import CallerDep
from platform_api.api.deps import UNAUTHENTICATED
from platform_api.api.llm import VelumClientDep
from platform_api.services import precedent_field_review
from platform_api.services.precedent_field_review import CoverageStatus

router = APIRouter(tags=["precedentes"])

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
    text: Annotated[str, Field(min_length=1, max_length=8000)]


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


@router.post(
    "/precedentes/revision-campo",
    operation_id="reviewPrecedentField",
    responses={
        **UNAUTHENTICATED,
        502: {"description": "The language model failed"},
        503: {"description": "The language model is not configured, unavailable or too slow"},
    },
)
async def review_field(body: FieldReviewIn, _caller: CallerDep, client: VelumClientDep) -> FieldReviewOut:
    """What the SEA asked a comparable project in this chapter, and whether the text answers it.

    Empty findings when the precedent has no rows for the theme (no model is called then)."""
    review = await precedent_field_review.review_field(Theme(body.theme), body.text, client)
    return FieldReviewOut(
        model=review.model,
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
