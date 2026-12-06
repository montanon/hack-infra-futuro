"""Similar projects: the finder the agent's tool calls, and a placeholder until Ricky's system lands.

TODO(HIF-37/HIF-46, Ricky): replace ``placeholder_similar_projects`` with an adapter over
``hif_similares.service.similar_projects(session, subject, limit=5)``. That function has no date
cutoff and excludes only expediente subjects, so the adapter must honour ``excluded_expedientes`` and
``filed_before`` itself. ``packages/similares`` is not in the API image yet either (Dockerfile change).
"""

from datetime import date
from typing import Protocol

from pydantic import BaseModel, Field

from platform_api.services.seia_evaluator.evaluation_contracts import Instrument


class SimilarProjectsQuery(BaseModel):
    typology: str = Field(min_length=1, description="Letra de tipología del RSEIA art. 3, p. ej. b.1.")
    instrument: Instrument | None = Field(default=None, description="DIA o EIA, si se quiere filtrar.")
    region: str | None = Field(default=None, description="Región del proyecto.")
    comuna: str | None = Field(default=None, description="Comuna del proyecto.")


class SimilarProject(BaseModel):
    expediente_id: str = Field(description="Id del expediente en e-SEIA.")
    name: str = Field(description="Nombre del proyecto.")
    typology: str | None = Field(default=None, description="Letra de tipología del RSEIA art. 3.")
    region: str | None = Field(default=None, description="Región del proyecto.")
    filed_on: date | None = Field(default=None, description="Fecha de presentación.")
    outcome: str | None = Field(default=None, description="Resultado de la evaluación, si terminó.")
    observation_summaries: list[str] = Field(
        default_factory=list, description="Resumen de las observaciones que recibió."
    )


class SimilarProjectsUnavailableError(RuntimeError):
    """The similar-projects system cannot answer; the agent continues without precedents."""


class SimilarProjectsFinder(Protocol):
    async def __call__(
        self,
        query: SimilarProjectsQuery,
        *,
        excluded_expedientes: frozenset[str],
        filed_before: date | None,
        limit: int,
    ) -> list[SimilarProject]: ...


async def placeholder_similar_projects(
    query: SimilarProjectsQuery,  # noqa: ARG001  # placeholder keeps the finder signature until HIF-37/HIF-46
    *,
    excluded_expedientes: frozenset[str],  # noqa: ARG001  # placeholder keeps the finder signature until HIF-37/HIF-46
    filed_before: date | None,  # noqa: ARG001  # placeholder keeps the finder signature until HIF-37/HIF-46
    limit: int,  # noqa: ARG001  # placeholder keeps the finder signature until HIF-37/HIF-46
) -> list[SimilarProject]:
    """TODO(HIF-37/HIF-46, Ricky): always unavailable until the real similares system is wired in."""
    raise SimilarProjectsUnavailableError("similar-projects system not integrated yet (HIF-37/HIF-46)")
