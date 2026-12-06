"""Shared adapter over ``hif_similares`` for the API, the SEIA evaluator and field review (HIF-263).

``hif_similares.service.similar_projects`` has no date cutoff and excludes only expediente-built
subjects (query subjects carry no id; adding a cutoff inside the package is an ADR-0023 change).
This module owns the single call into ``hif_similares``, resolves missing comuna/region from the
point when coordinates are given (HIF-170), and enforces ``excluded_expedientes`` and a strict
``filed_before`` cutoff before rebuilding the result so excluded or post-cutoff expedientes never
leak into ``similars``, ``timeline``, ``catalog``, ``prediction`` or ``coverage``.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import replace
from datetime import date
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session
from sqlmodel import col

from hif_db.models import Expediente as InventoryRow
from hif_db.models import Region
from hif_db.repositories import ComunaRepository
from hif_similares.matching import Subject, subject_from_query
from hif_similares.predict import Prediction, predict
from hif_similares.service import Similar, SimilaresResult, similar_projects
from hif_similares.unify import unify_problems, unify_timeline

_OVERFETCH_FACTOR = 4
_OVERFETCH_PADDING = 20
_EMPTY_AFTER_FILTER_NOTE = "sin predicción: ningún proyecto comparable tras aplicar los filtros"


def _resolve_geography(session: Session, lon: float, lat: float) -> tuple[str | None, str | None]:
    """The comuna and region the point falls in, from the INE comuna polygon layer (HIF-170).

    The region label is ``Region.roman`` — the same labels the SEIA snapshot's REGION column
    uses, so it joins exactly with the inventory rows. A point outside every comuna outline
    (the sea, a border gap) or a territory layer not loaded resolves to ``(None, None)``:
    honest, and the matcher falls back to distance bands.
    """
    comuna = ComunaRepository(session).containing(lon, lat)
    if comuna is None:
        return None, None
    region = session.get(Region, comuna.region_code)
    return comuna.name, (region.roman if region is not None else None)


def _build_subject(
    *,
    letra_tipologia: str,
    lon: float | None,
    lat: float | None,
    comuna: str | None,
    region: str | None,
    via: str | None,
    inversion_us: Decimal | None,
) -> Subject:
    if lon is not None and lat is not None:
        return subject_from_query(
            lon=lon,
            lat=lat,
            letra_tipologia=letra_tipologia,
            comuna=comuna,
            region=region,
            via=via,
            inversion_us=inversion_us,
        )
    return Subject(
        letra_tipologia=letra_tipologia,
        via=via,
        comuna=comuna,
        region=region,
        estado=None,
        fecha_presentacion=None,
        inversion_us=inversion_us,
        lon=None,
        lat=None,
        id_expediente=None,
    )


def _is_visible(similar: Similar, excluded_expedientes: frozenset[str], filed_before: date | None) -> bool:
    if similar.scored.id_expediente in excluded_expedientes:
        return False
    return filed_before is None or similar.filed_on is None or similar.filed_on < filed_before


def _visible_similars(
    result: SimilaresResult,
    excluded_expedientes: frozenset[str],
    filed_before: date | None,
) -> list[Similar]:
    return [s for s in result.similars if _is_visible(s, excluded_expedientes, filed_before)]


def _rebuild_result(result: SimilaresResult, kept: tuple[Similar, ...]) -> SimilaresResult:
    """Recompute aggregates from ``kept`` alone so filtered-out expedientes cannot leak."""
    expedientes = tuple(s.expediente for s in kept if s.expediente is not None)
    sin_expediente = tuple(s.scored.id_expediente for s in kept if s.expediente_coverage == "sin_expediente")
    sin_problemas = tuple(
        s.expediente.id for s in kept if s.expediente is not None and s.expediente.problems_coverage.level == "none"
    )
    coverage = replace(result.coverage, sin_expediente=sin_expediente, sin_problemas=sin_problemas)
    if not kept:
        return SimilaresResult(
            similars=(),
            timeline=(),
            catalog=(),
            prediction=Prediction(
                dias_hasta_rca=None,
                icsara_rounds=None,
                problemas_esperados=(),
                outcome_prevalence=(),
                note=_EMPTY_AFTER_FILTER_NOTE,
            ),
            coverage=coverage,
        )
    return SimilaresResult(
        similars=kept,
        timeline=unify_timeline(expedientes),
        catalog=unify_problems(expedientes),
        prediction=predict(kept),
        coverage=coverage,
    )


def find_similares(
    session: Session,
    *,
    letra_tipologia: str,
    lon: float | None = None,
    lat: float | None = None,
    comuna: str | None = None,
    region: str | None = None,
    via: str | None = None,
    inversion_us: Decimal | None = None,
    excluded_expedientes: frozenset[str] = frozenset(),
    filed_before: date | None = None,
    limit: int = 5,
) -> SimilaresResult:
    """Run ``hif_similares`` through one shared adapter, honouring denylist and date cutoff.

    When ``lon`` and ``lat`` are given, any missing ``comuna``/``region`` is resolved from the
    polygon layer so the comuna and region stages can fire. When ``excluded_expedientes`` or
    ``filed_before`` is active, the adapter over-fetches past filtered-out candidates (expanding
    to the stage's ``considered`` count if needed) and rebuilds the result from the surviving
    similars only.
    """
    if (comuna is None or region is None) and lon is not None and lat is not None:
        resolved_comuna, resolved_region = _resolve_geography(session, lon, lat)
        comuna = comuna if comuna is not None else resolved_comuna
        region = region if region is not None else resolved_region

    subject = _build_subject(
        letra_tipologia=letra_tipologia,
        lon=lon,
        lat=lat,
        comuna=comuna,
        region=region,
        via=via,
        inversion_us=inversion_us,
    )

    if not excluded_expedientes and filed_before is None:
        return similar_projects(session, subject, limit=limit)

    fetch_limit = max(limit * _OVERFETCH_FACTOR, limit + len(excluded_expedientes) + _OVERFETCH_PADDING)
    result = similar_projects(session, subject, limit=fetch_limit)
    visible = _visible_similars(result, excluded_expedientes, filed_before)
    if len(visible) < limit and result.coverage.considered > fetch_limit:
        result = similar_projects(session, subject, limit=result.coverage.considered)
        visible = _visible_similars(result, excluded_expedientes, filed_before)

    kept = tuple(visible[:limit])
    if kept == result.similars:
        return result
    return _rebuild_result(result, kept)


def inventory_rows_by_id(session: Session, expediente_ids: Sequence[str]) -> dict[str, InventoryRow]:
    """Load inventory ``Expediente`` rows keyed by string ``seia_id`` in one query (no N+1)."""
    seia_ids = [int(eid) for eid in expediente_ids if eid.isdigit()]
    if not seia_ids:
        return {}
    rows = session.scalars(select(InventoryRow).where(col(InventoryRow.seia_id).in_(seia_ids))).all()
    return {str(row.seia_id): row for row in rows if row.seia_id is not None}
