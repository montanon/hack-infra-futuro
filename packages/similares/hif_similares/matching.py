"""Matching: deterministic scoring of candidate expedientes over the shared kernel (HIF-37, ADR-0023)."""

from __future__ import annotations

import math
import re
import struct
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from typing import cast

from geoalchemy2 import WKBElement
from sqlalchemy import ColumnElement, literal
from sqlalchemy.orm import Session
from sqlmodel import col

from hif_db.models import Expediente
from hif_db.text import name_key
from hif_similares import weights
from hif_similares._queries import (
    DEFAULT_WIDENED,
    PROXIMITY_MID_KM,
    PROXIMITY_NEAR_KM,
    CandidateGeo,
    fetch_candidates,
    fetch_subject_row,
    letter,
    same_comuna_sql,
    stage_specs,
)

_OUTCOME_CLASS = {"Aprobado": "approved", "Rechazado": "rejected"}
_GEO_PROXIMITY_DEGREES = 0.01  # pre-HIF-170 fallback for an expediente subject with no comuna
_EARTH_RADIUS_KM = 6371.0
_YEAR_CLOSE_MAX_DIFF = 1
_YEAR_NEAR_MAX_DIFF = 3
_COST_CLOSE_MAX_RATIO = 2
_COST_NEAR_MAX_RATIO = 4
_POINT_TEXT = re.compile(r"POINT\s*\(\s*(-?[\d.]+)\s+(-?[\d.]+)\s*\)", re.IGNORECASE)
_EMPTY_NOTE = "ningún proyecto comparable en el inventario"


class UnknownProjectError(Exception):
    """The subject id is not in the kernel's expediente table."""


@dataclass(frozen=True)
class Subject:
    """What a project is matched as: either a real expediente or a query (point + typology)."""

    letra_tipologia: str | None
    via: str | None
    comuna: str | None
    region: str | None
    estado: str | None
    fecha_presentacion: date | None
    inversion_us: Decimal | None
    lon: float | None
    lat: float | None
    id_expediente: str | None  # None for a query subject; find_similars excludes this id


@dataclass(frozen=True)
class ScoredSimilar:
    id_expediente: str
    score: int
    reasons: tuple[str, ...]
    year_diff: int | None = None


@dataclass(frozen=True)
class MatchCoverage:
    stage: int
    widened: tuple[str, ...]
    considered: int
    note: str


def subject_from_query(
    *,
    lon: float,
    lat: float,
    letra_tipologia: str,
    comuna: str | None = None,
    region: str | None = None,
    via: str | None = None,
    inversion_us: Decimal | None = None,
) -> Subject:
    """A query subject: a point plus a tipología. The caller supplies the comuna/region (the
    platform service resolves them from the point against the comuna polygon layer); without
    them, geography is scored by distance bands around the point (HIF-170)."""
    return Subject(
        letra_tipologia=letra_tipologia,
        via=via,
        comuna=comuna,
        region=region,
        estado=None,
        fecha_presentacion=None,
        inversion_us=inversion_us,
        lon=lon,
        lat=lat,
        id_expediente=None,
    )


def subject_from_expediente(session: Session, id_expediente: str) -> Subject:
    """The subject of a real expediente row, with PostGIS ST_X/ST_Y and resolved comuna."""
    found = fetch_subject_row(session, int(id_expediente))
    if found is None:
        raise UnknownProjectError(id_expediente)
    row, lon, lat, comuna_name = found
    return Subject(
        letra_tipologia=row.typology_letter,
        via=row.instrument,
        comuna=comuna_name or row.comunas_text,
        region=row.region_label,
        estado=row.listing_status,
        fecha_presentacion=row.filed_on,
        inversion_us=row.investment_usd,
        lon=lon,
        lat=lat,
        id_expediente=str(row.seia_id),
    )


def coordinates(candidate: Expediente) -> tuple[float | None, float | None]:
    """The row's surveyed point as ``(lon, lat)``, or ``(None, None)`` when it has none.

    Fallback for callers holding an ORM row outside the PostGIS query path (direct
    ``score_candidate`` calls and ``service.py``). Only ``surveyed`` points count.
    """
    if candidate.location is None or candidate.location_quality != "surveyed":
        return None, None
    location: object = candidate.location
    if isinstance(location, str):
        match = _POINT_TEXT.search(location)
        if match is None:
            return None, None
        return float(match.group(1)), float(match.group(2))
    data = cast(WKBElement, location).data
    if isinstance(data, str):
        data = bytes.fromhex(data)
    _byte_order, _geom_type, x, y = struct.unpack("<BIdd", bytes(data)[:21])
    return x, y


def distance_km(a_lon: float, a_lat: float, b_lon: float, b_lat: float) -> float:
    """Great-circle distance in kilometres (haversine). Deterministic: same points, same distance."""
    a_lat_r, b_lat_r = math.radians(a_lat), math.radians(b_lat)
    d_lat = b_lat_r - a_lat_r
    d_lon = math.radians(b_lon - a_lon)
    h = math.sin(d_lat / 2) ** 2 + math.cos(a_lat_r) * math.cos(b_lat_r) * math.sin(d_lon / 2) ** 2
    return 2 * _EARTH_RADIUS_KM * math.asin(math.sqrt(h))


def _query_proximity(subject: Subject, candidate: Expediente, geo: CandidateGeo | None) -> tuple[int, str] | None:
    if geo is not None:
        within_near, within_mid = geo.within_near, geo.within_mid
    else:
        lon, lat = coordinates(candidate)
        if subject.lon is None or subject.lat is None or lon is None or lat is None:
            return None
        km = distance_km(subject.lon, subject.lat, lon, lat)
        within_near, within_mid = km <= PROXIMITY_NEAR_KM, km <= PROXIMITY_MID_KM
    if within_near:
        return weights.PROXIMITY_NEAR, f"a menos de {int(PROXIMITY_NEAR_KM)} km del punto consultado"
    if within_mid:
        return weights.PROXIMITY_MID, f"a menos de {int(PROXIMITY_MID_KM)} km del punto consultado"
    return None


def _expediente_proximity(subject: Subject, candidate: Expediente, geo: CandidateGeo | None) -> tuple[int, str] | None:
    if subject.comuna is not None or subject.lon is None or subject.lat is None:
        return None
    lon, lat = (geo.lon, geo.lat) if geo is not None else coordinates(candidate)
    if (
        lon is not None
        and lat is not None
        and abs(subject.lon - lon) < _GEO_PROXIMITY_DEGREES
        and abs(subject.lat - lat) < _GEO_PROXIMITY_DEGREES
    ):
        return weights.SAME_COMUNA, "misma comuna (por proximidad geográfica)"
    return None


def _location_points(
    subject: Subject, candidate: Expediente, geo: CandidateGeo | None = None
) -> tuple[int, str | None]:
    same_comuna = (
        geo.same_comuna
        if geo is not None
        else (
            subject.comuna is not None
            and candidate.comunas_text is not None
            and name_key(subject.comuna) == name_key(candidate.comunas_text)
        )
    )
    if same_comuna:
        return weights.SAME_COMUNA, "misma comuna"
    if subject.lon is not None and subject.lat is not None:
        fn = _query_proximity if subject.id_expediente is None else _expediente_proximity
        proximity = fn(subject, candidate, geo)
        if proximity is not None:
            return proximity
    if subject.region is not None and subject.region == candidate.region_label:
        return weights.SAME_REGION, "misma región"
    return 0, None


def _tipology_points(subject: Subject, candidate: Expediente) -> tuple[int, str | None]:
    if subject.letra_tipologia is None or candidate.typology_letter is None:
        return 0, None
    if subject.letra_tipologia == candidate.typology_letter:
        return weights.TIPOLOGY_EXACT, "misma tipología exacta"
    if letter(subject.letra_tipologia) == letter(candidate.typology_letter):
        return weights.TIPOLOGY_LETTER, "misma letra de tipología"
    return 0, None


def _instrument_points(subject: Subject, candidate: Expediente) -> tuple[int, str | None]:
    if subject.via is not None and candidate.instrument is not None and subject.via == candidate.instrument:
        return weights.SAME_INSTRUMENT, "misma vía de evaluación"
    return 0, None


def _status_points(subject: Subject, candidate: Expediente) -> tuple[int, str | None]:
    if subject.estado is None or candidate.listing_status is None:
        return 0, None
    if subject.estado == candidate.listing_status:
        return weights.SAME_STATUS, "mismo estado de evaluación"
    subject_class = _OUTCOME_CLASS.get(subject.estado)
    if subject_class is not None and subject_class == _OUTCOME_CLASS.get(candidate.listing_status):
        return weights.SAME_OUTCOME_CLASS, "misma clase de resultado"
    return 0, None


def _year_diff(subject: Subject, candidate: Expediente) -> int | None:
    if subject.fecha_presentacion is None or candidate.filed_on is None:
        return None
    return abs(subject.fecha_presentacion.year - candidate.filed_on.year)


def _year_points_for(diff: int | None) -> tuple[int, str | None]:
    if diff is None:
        return 0, None
    if diff <= _YEAR_CLOSE_MAX_DIFF:
        return weights.YEAR_CLOSE, "año de presentación cercano (≤1 año)"
    if diff <= _YEAR_NEAR_MAX_DIFF:
        return weights.YEAR_NEAR, "año de presentación similar (≤3 años)"
    return 0, None


def _cost_points(subject: Subject, candidate: Expediente) -> tuple[int, str | None]:
    s_inv, c_inv = subject.inversion_us, candidate.investment_usd
    if s_inv is None or c_inv is None or s_inv <= 0 or c_inv <= 0:
        return 0, None
    ratio = max(s_inv, c_inv) / min(s_inv, c_inv)
    if ratio <= _COST_CLOSE_MAX_RATIO:
        return weights.COST_CLOSE, "inversión similar (factor ≤2)"
    if ratio <= _COST_NEAR_MAX_RATIO:
        return weights.COST_NEAR, "inversión parecida (factor ≤4)"
    return 0, None


def score_candidate(subject: Subject, candidate: Expediente, *, geo: CandidateGeo | None = None) -> ScoredSimilar:
    year_diff = _year_diff(subject, candidate)
    points_and_reasons = (
        _tipology_points(subject, candidate),
        _location_points(subject, candidate, geo),
        _instrument_points(subject, candidate),
        _status_points(subject, candidate),
        _year_points_for(year_diff),
        _cost_points(subject, candidate),
    )
    score = sum(points for points, _ in points_and_reasons)
    reasons = tuple(reason for _, reason in points_and_reasons if reason is not None)
    return ScoredSimilar(id_expediente=str(candidate.seia_id), score=score, reasons=reasons, year_diff=year_diff)


def _effective_widened(subject: Subject, widened: tuple[str, ...]) -> tuple[str, ...]:
    """Only the criteria the subject actually had and the stage relaxed. A map query without a
    comuna never "widened" comuna: the filter never existed (HIF-170)."""
    return tuple(
        criterion
        for criterion in widened
        if not (
            (criterion == "comuna" and subject.comuna is None) or (criterion == "region" and subject.region is None)
        )
    )


def _coverage_note(subject: Subject, stage: int, matched: int) -> str:
    note = f"{matched} proyecto(s) comparable(s) en la etapa {stage}"
    if subject.id_expediente is None:  # a query subject: declare the geography in use (HIF-170)
        if subject.comuna is not None or subject.region is not None:
            note += "; geografía: comuna/región del punto consultado, la distancia desempata el puntaje"
        elif subject.lon is not None and subject.lat is not None:
            note += "; geografía: bandas de distancia alrededor del punto consultado (sin comuna/región para filtrar)"
    return note


def find_similars(
    session: Session, subject: Subject, *, limit: int = 5, min_results: int = 3
) -> tuple[tuple[ScoredSimilar, ...], MatchCoverage]:
    if subject.letra_tipologia is None:
        return (), MatchCoverage(4, _effective_widened(subject, DEFAULT_WIDENED), 0, _EMPTY_NOTE)

    base: list[ColumnElement[bool]] = [col(Expediente.seia_id).is_not(None)]
    if subject.id_expediente is not None and subject.id_expediente.isdigit():
        base.append(col(Expediente.seia_id) != int(subject.id_expediente))

    comuna_expr = same_comuna_sql(session, subject.comuna) if subject.comuna is not None else None
    select_comuna: ColumnElement[bool] = comuna_expr if comuna_expr is not None else literal(False)

    best_stage, best_widened = 4, DEFAULT_WIDENED
    best_matches: list[tuple[Expediente, CandidateGeo]] = []
    for stage, widened, extra, threshold in stage_specs(
        subject, subject.letra_tipologia, comuna_expr, min_results=min_results, limit=limit
    ):
        matches = fetch_candidates(session, subject, [*base, *extra], select_comuna)
        best_stage, best_widened, best_matches = stage, widened, matches
        if len(matches) >= threshold:
            break

    if not best_matches:
        return (), MatchCoverage(best_stage, _effective_widened(subject, best_widened), 0, _EMPTY_NOTE)

    query_geo = subject.id_expediente is None and subject.lon is not None and subject.lat is not None
    # Ties break by presentation-year gap, then — for query subjects only — by closeness to
    # the subject's point (nearer first; a candidate without coordinates sorts last), and
    # only then by id (HIF-170).
    ranked = [
        (
            score_candidate(subject, exp, geo=geo),
            geo.distance_m if query_geo and geo.distance_m is not None else math.inf,
        )
        for exp, geo in best_matches
    ]
    ranked.sort(key=lambda pair: (-pair[0].score, pair[0].year_diff or 0, pair[1], pair[0].id_expediente))
    limited = tuple(scored for scored, _ in ranked[:limit])
    return limited, MatchCoverage(
        stage=best_stage,
        widened=_effective_widened(subject, best_widened),
        considered=len(best_matches),
        note=_coverage_note(subject, best_stage, len(best_matches)),
    )
