"""The similares service: matching + expedientes + unification + prediction (HIF-37)."""

from dataclasses import dataclass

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
        note=f"no prediction: {reason}",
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
    reason = coverage.nota or "no similar projects found for the subject"
    return SimilaresResult(
        similars=(), timeline=(), catalog=(), prediction=_empty_prediction(reason), coverage=coverage
    )


def similar_projects(session: Session, subject: Subject, *, limit: int = 5) -> SimilaresResult:
    scored, match_coverage = find_similars(session, subject, limit=limit)
    if not scored:
        return _empty_result(match_coverage)

    ids = [candidate.id_expediente for candidate in scored]
    rows = session.scalars(
        select(ExpedienteRow).where(col(ExpedienteRow.seia_id).in_(int(id_expediente) for id_expediente in ids))
    ).all()
    estado_by_id = {str(row.seia_id): row.listing_status for row in rows}
    coordinates_by_id = {str(row.seia_id): coordinates(row) for row in rows}

    similars: list[Similar] = []
    loaded_expedientes: list[Expediente] = []
    sin_expediente: list[str] = []
    sin_problemas: list[str] = []
    for candidate in scored:
        lon, lat = coordinates_by_id.get(candidate.id_expediente, (None, None))
        try:
            expediente = load_expediente(candidate.id_expediente)
        except ExpedienteNotAvailableError:
            similars.append(
                Similar(
                    scored=candidate,
                    expediente=None,
                    expediente_coverage="sin_expediente",
                    estado=estado_by_id.get(candidate.id_expediente),
                    lon=lon,
                    lat=lat,
                )
            )
            sin_expediente.append(candidate.id_expediente)
            continue

        loaded_expedientes.append(expediente)
        if expediente.problems_coverage.level == "none":
            sin_problemas.append(expediente.id)
        similars.append(
            Similar(
                scored=candidate,
                expediente=expediente,
                expediente_coverage="full",
                estado=estado_by_id.get(candidate.id_expediente),
                lon=lon,
                lat=lat,
            )
        )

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
