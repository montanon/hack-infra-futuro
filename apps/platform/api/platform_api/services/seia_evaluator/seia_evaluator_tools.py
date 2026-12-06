"""The evaluator's run dependencies and its tools. Tool docstrings are Spanish: the model reads them.

Any denylist or cutoff comes from ``ctx.deps``, never from the model's arguments, so a model cannot
widen what it sees (leakage rule, SEIA_EVALUATOR_DEVELOPER_GUIDE.md).
"""

import logging
from dataclasses import dataclass, field
from datetime import date

from pydantic import BaseModel, Field
from pydantic_ai import FunctionToolset, ModelRetry, RunContext

from platform_api.services.seia_evaluator.context_packs import ContextPack, ContextPackSelector
from platform_api.services.seia_evaluator.similar_projects import (
    SimilarProject,
    SimilarProjectsFinder,
    SimilarProjectsQuery,
    SimilarProjectsUnavailableError,
)

logger = logging.getLogger(__name__)

MAX_SIMILAR_PROJECTS = 10
TOOL_RETRIES = 2


@dataclass(frozen=True)
class SeiaEvaluatorDeps:
    context_packs: tuple[ContextPack, ...]
    selector: ContextPackSelector
    similar_projects: SimilarProjectsFinder
    excluded_expedientes: frozenset[str]
    filed_before: date | None
    # The round-1 ICSARA numbers a round-2 follow-up may point to; empty in round 1.
    previous_observation_numbers: frozenset[int] = field(default_factory=frozenset)


class SimilarProjectsAnswer(BaseModel):
    available: bool = Field(description="Si el sistema de proyectos similares respondió.")
    projects: list[SimilarProject] = Field(description="Proyectos similares presentados antes del evaluado.")
    note: str = Field(description="Cómo usar esta respuesta.")


UNAVAILABLE_NOTE = "Sistema de proyectos similares no disponible; continúa sin precedentes y no los inventes."
EMPTY_NOTE = "No se encontraron proyectos similares; continúa sin precedentes y no los inventes."
FOUND_NOTE = "Precedentes solo como orientación; no copies sus hechos al proyecto evaluado."

seia_evaluator_toolset: FunctionToolset[SeiaEvaluatorDeps] = FunctionToolset()


def _is_visible(project: SimilarProject, excluded: frozenset[str], filed_before: date | None) -> bool:
    if project.expediente_id in excluded:
        return False
    return filed_before is None or project.filed_on is None or project.filed_on < filed_before


@seia_evaluator_toolset.tool(retries=TOOL_RETRIES)
async def find_similar_projects(
    ctx: RunContext[SeiaEvaluatorDeps],
    typology: str,
    region: str | None = None,
    comuna: str | None = None,
    limit: int = 5,
) -> SimilarProjectsAnswer:
    """Busca proyectos ya evaluados parecidos al que revisas, presentados antes que él.

    Puede responder available=false: entonces sigue sin precedentes y nunca los inventes.

    Args:
        typology: Letra de tipología del RSEIA art. 3, obligatoria y no vacía, p. ej. b.1.
        region: Región del proyecto, si se conoce.
        comuna: Comuna del proyecto, si se conoce.
        limit: Cuántos proyectos traer, entre 1 y 10.
    """
    if not typology.strip():
        raise ModelRetry("typology es obligatorio: indica la letra de tipología del RSEIA art. 3, p. ej. b.1.")
    if not 1 <= limit <= MAX_SIMILAR_PROJECTS:
        raise ModelRetry(f"limit debe estar entre 1 y {MAX_SIMILAR_PROJECTS}.")

    deps = ctx.deps
    query = SimilarProjectsQuery(typology=typology.strip(), region=region, comuna=comuna)
    try:
        found = await deps.similar_projects(
            query, excluded_expedientes=deps.excluded_expedientes, filed_before=deps.filed_before, limit=limit
        )
    except SimilarProjectsUnavailableError as exc:
        logger.warning("similar projects unavailable: %s", exc)
        return SimilarProjectsAnswer(available=False, projects=[], note=UNAVAILABLE_NOTE)

    # The finder is trusted to filter, but a leak here would put a held-out case in context: check again.
    visible = [p for p in found if _is_visible(p, deps.excluded_expedientes, deps.filed_before)][:limit]
    return SimilarProjectsAnswer(available=True, projects=visible, note=FOUND_NOTE if visible else EMPTY_NOTE)
