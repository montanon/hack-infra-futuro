"""The similares service: matching + expedientes + unification + prediction (HIF-37)."""

from collections.abc import Mapping
from dataclasses import dataclass, replace
from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session
from sqlmodel import col

from hif_db.models import Expediente as ExpedienteRow
from hif_similares.expediente import Expediente, ExpedienteNotAvailableError, load_expediente
from hif_similares.matching import (
    MatchCoverage,
    ScoredSimilar,
    Subject,
    coordinates,
    find_similars,
    subject_from_expediente,
)
from hif_similares.predict import Prediction, predict
from hif_similares.unify import CatalogEntry, UnifiedHito, unify_problems, unify_timeline


@dataclass(frozen=True)
class Similar:
    scored: ScoredSimilar
    expediente: Expediente | None
    expediente_coverage: str
    # None only when the inventory row itself carries no listing status.
    estado: str | None
    # The inventory row's surveyed point; None when the row has no surveyed location.
    lon: float | None
    lat: float | None
    # The inventory row's presentation and qualification dates (HIF-239); None when it has none.
    filed_on: date | None = None
    qualified_on: date | None = None
    # Documents of the downloaded e-SEIA index (0 when none), and how many are ICSARA requests;
    # the latter is None when the index gives no usable round count.
    index_documents: int = 0
    icsara_documents: int | None = None


@dataclass(frozen=True)
class IndexInfo:
    """What the downloaded e-SEIA index of one expediente says, looked up by the caller."""

    documents: int
    icsara: int | None


@dataclass(frozen=True)
class ResultCoverage:
    stage: int
    widened: tuple[str, ...]
    considered: int
    sin_expediente: tuple[str, ...]
    sin_problemas: tuple[str, ...]
    nota: str


@dataclass(frozen=True)
class SimilaresResult:
    similars: tuple[Similar, ...]
    timeline: tuple[UnifiedHito, ...]
    catalog: tuple[CatalogEntry, ...]
    prediction: Prediction
    coverage: ResultCoverage


def _empty_prediction(reason: str) -> Prediction:
    return Prediction(
        dias_hasta_rca=None,
        icsara_rounds=None,
        problemas_esperados=(),
        outcome_prevalence=(),
        note=f"sin predicción: {reason}",
    )


def _empty_result(match_coverage: MatchCoverage | None = None) -> SimilaresResult:
    coverage = ResultCoverage(
        stage=match_coverage.stage if match_coverage is not None else 0,
        widened=match_coverage.widened if match_coverage is not None else (),
        considered=match_coverage.considered if match_coverage is not None else 0,
        sin_expediente=(),
        sin_problemas=(),
        nota=match_coverage.note if match_coverage is not None else "",
    )
    reason = coverage.nota or "no se encontraron proyectos similares"
    return SimilaresResult(
        similars=(), timeline=(), catalog=(), prediction=_empty_prediction(reason), coverage=coverage
    )


def _similar(
    candidate: ScoredSimilar,
    row: ExpedienteRow | None,
    expediente: Expediente | None,
    coverage: str,
) -> Similar:
    lon, lat = coordinates(row) if row is not None else (None, None)
    return Similar(
        scored=candidate,
        expediente=expediente,
        expediente_coverage=coverage,
        estado=row.listing_status if row is not None else None,
        lon=lon,
        lat=lat,
        filed_on=row.filed_on if row is not None else None,
        qualified_on=row.qualified_on if row is not None else None,
    )


def similar_projects(session: Session, subject: Subject, *, limit: int = 5) -> SimilaresResult:
    scored, match_coverage = find_similars(session, subject, limit=limit)
    if not scored:
        return _empty_result(match_coverage)

    ids = [candidate.id_expediente for candidate in scored]
    rows = session.scalars(
        select(ExpedienteRow).where(col(ExpedienteRow.seia_id).in_(int(id_expediente) for id_expediente in ids))
    ).all()
    rows_by_id = {str(row.seia_id): row for row in rows}

    similars: list[Similar] = []
    loaded_expedientes: list[Expediente] = []
    sin_expediente: list[str] = []
    sin_problemas: list[str] = []
    for candidate in scored:
        row = rows_by_id.get(candidate.id_expediente)

        where = (candidate, row)
        try:
            expediente = load_expediente(candidate.id_expediente)
        except ExpedienteNotAvailableError:
            similars.append(_similar(*where, None, "sin_expediente"))
            sin_expediente.append(candidate.id_expediente)
            continue

        loaded_expedientes.append(expediente)
        if expediente.problems_coverage.level == "none":
            sin_problemas.append(expediente.id)
        similars.append(_similar(*where, expediente, "full"))

    timeline = unify_timeline(tuple(loaded_expedientes))
    catalog = unify_problems(tuple(loaded_expedientes))
    prediction = predict(tuple(similars))

    coverage = ResultCoverage(
        stage=match_coverage.stage,
        widened=match_coverage.widened,
        considered=match_coverage.considered,
        sin_expediente=tuple(sin_expediente),
        sin_problemas=tuple(sin_problemas),
        nota=match_coverage.note,
    )
    return SimilaresResult(
        similars=tuple(similars),
        timeline=timeline,
        catalog=catalog,
        prediction=prediction,
        coverage=coverage,
    )


def similar_projects_for_expediente(session: Session, id_expediente: str, *, limit: int = 5) -> SimilaresResult:
    subject = subject_from_expediente(session, id_expediente)
    return similar_projects(session, subject, limit=limit)


def apply_index(result: SimilaresResult, index: Mapping[str, IndexInfo]) -> SimilaresResult:
    """Fold the downloaded e-SEIA indexes into a result (HIF-239): similars without a mined pack
    that have stored documents are covered ("indice_descargado") and their ICSARA counts feed the
    prediction, which is recomputed. The caller looks the indexes up (the database is its layer)."""
    if not index or not result.similars:
        return result
    similars: list[Similar] = []
    for similar in result.similars:
        info = index.get(similar.scored.id_expediente)
        if info is None or info.documents == 0:
            similars.append(similar)
            continue
        coverage = similar.expediente_coverage
        if similar.expediente is None:
            coverage = "indice_descargado"
        similars.append(
            replace(similar, expediente_coverage=coverage, index_documents=info.documents, icsara_documents=info.icsara)
        )
    sin_expediente = tuple(s.scored.id_expediente for s in similars if s.expediente_coverage == "sin_expediente")
    return replace(
        result,
        similars=tuple(similars),
        prediction=predict(tuple(similars)),
        coverage=replace(result.coverage, sin_expediente=sin_expediente),
    )
