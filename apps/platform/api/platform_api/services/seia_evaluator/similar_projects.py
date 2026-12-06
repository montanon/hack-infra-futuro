"""Similar projects: the finder the evaluator agent's tool calls, backed by ``similares_adapter`` (HIF-263).

Delegates matching, denylist exclusion and the strict ``filed_before`` cutoff to the shared
``platform_api.services.similares_adapter`` over ``hif_similares`` so the API and the evaluator
share one implementation.
"""

from __future__ import annotations

import asyncio
from datetime import date
from typing import Protocol

from pydantic import BaseModel, Field
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from hif_db import service as db_service
from platform_api.services.seia_evaluator.evaluation_contracts import Instrument
from platform_api.services.similares_adapter import find_similares, inventory_rows_by_id

_MAX_OBSERVATION_SUMMARIES = 20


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


def _find_in_session(
    session: Session,
    query: SimilarProjectsQuery,
    *,
    excluded_expedientes: frozenset[str],
    filed_before: date | None,
    limit: int,
) -> list[SimilarProject]:
    result = find_similares(
        session,
        letra_tipologia=query.typology,
        comuna=query.comuna,
        region=query.region,
        via=query.instrument.value if query.instrument is not None else None,
        excluded_expedientes=excluded_expedientes,
        filed_before=filed_before,
        limit=limit,
    )
    ids = [similar.scored.id_expediente for similar in result.similars]
    inventory = inventory_rows_by_id(session, ids)
    projects: list[SimilarProject] = []
    for similar in result.similars:
        expediente_id = similar.scored.id_expediente
        row = inventory.get(expediente_id)
        summaries = (
            [p.summary for p in similar.expediente.problems if p.summary][:_MAX_OBSERVATION_SUMMARIES]
            if similar.expediente is not None
            else []
        )
        projects.append(
            SimilarProject(
                expediente_id=expediente_id,
                name=row.name if row is not None else f"Expediente {expediente_id}",
                typology=row.typology_letter if row is not None else None,
                region=row.region_label if row is not None else None,
                filed_on=similar.filed_on,
                outcome=similar.estado,
                observation_summaries=summaries,
            )
        )
    return projects


def similar_projects_finder(session: Session) -> SimilarProjectsFinder:
    """Return a ``SimilarProjectsFinder`` backed by the shared ``similares_adapter`` on ``session``."""

    async def _find(
        query: SimilarProjectsQuery,
        *,
        excluded_expedientes: frozenset[str],
        filed_before: date | None,
        limit: int,
    ) -> list[SimilarProject]:
        try:
            return _find_in_session(
                session,
                query,
                excluded_expedientes=excluded_expedientes,
                filed_before=filed_before,
                limit=limit,
            )
        except SQLAlchemyError as exc:
            raise SimilarProjectsUnavailableError("similar-projects database unavailable") from exc

    return _find


def _find_with_default_db(
    query: SimilarProjectsQuery,
    *,
    excluded_expedientes: frozenset[str],
    filed_before: date | None,
    limit: int,
) -> list[SimilarProject]:
    try:
        with db_service.get_database_service().read() as session:
            return _find_in_session(
                session,
                query,
                excluded_expedientes=excluded_expedientes,
                filed_before=filed_before,
                limit=limit,
            )
    except SQLAlchemyError as exc:
        raise SimilarProjectsUnavailableError("similar-projects database unavailable") from exc


async def default_similar_projects(
    query: SimilarProjectsQuery,
    *,
    excluded_expedientes: frozenset[str],
    filed_before: date | None,
    limit: int,
) -> list[SimilarProject]:
    """Default ``SimilarProjectsFinder``: queries ``similares_adapter`` on a read-only DB session."""
    return await asyncio.to_thread(
        _find_with_default_db,
        query,
        excluded_expedientes=excluded_expedientes,
        filed_before=filed_before,
        limit=limit,
    )


# Kept under its original name so ``seia_evaluator_agent.py`` uses the real adapter by default.
placeholder_similar_projects: SimilarProjectsFinder = default_similar_projects
