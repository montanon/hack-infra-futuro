"""Matching: deterministic scoring of candidate expedientes over the shared kernel (HIF-37, ADR-0023)."""

from __future__ import annotations

import math
import re
import struct
from collections.abc import Callable
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from typing import cast

from geoalchemy2 import WKBElement
from sqlalchemy import select
from sqlalchemy.orm import Session
from sqlmodel import col

from hif_db.models import Expediente
from hif_db.text import name_key
from hif_similares import weights

_APPROVED = {"Aprobado"}
_REJECTED = {"Rechazado"}
_GEO_PROXIMITY_DEGREES = 0.01  # the pre-HIF-170 fallback for an expediente subject with no comuna
_PROXIMITY_NEAR_KM = 10.0  # strong: closer than most comunas are wide (HIF-170)
_PROXIMITY_MID_KM = 50.0  # moderate: same corner of the region (HIF-170)
_EARTH_RADIUS_KM = 6371.0
_YEAR_CLOSE_MAX_DIFF = 1
_YEAR_NEAR_MAX_DIFF = 3
_COST_CLOSE_MAX_RATIO = 2
_COST_NEAR_MAX_RATIO = 4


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
    """The subject of a real expediente row."""
    row = session.scalars(select(Expediente).where(col(Expediente.seia_id) == int(id_expediente))).one_or_none()
    if row is None:
        raise UnknownProjectError(id_expediente)
    lon, lat = coordinates(row)
    return Subject(
        letra_tipologia=row.typology_letter,
        via=row.instrument,
        comuna=row.comunas_text,
        region=row.region_label,
        estado=row.listing_status,
        fecha_presentacion=row.filed_on,
        inversion_us=row.investment_usd,
        lon=lon,
        lat=lat,
        id_expediente=str(row.seia_id),
    )


@dataclass(frozen=True)
class ScoredSimilar:
    id_expediente: str
    score: int
    reasons: tuple[str, ...]


@dataclass(frozen=True)
class MatchCoverage:
    stage: int
    widened: tuple[str, ...]
    considered: int
    note: str


def _letter(letra_tipologia: str) -> str:
    return letra_tipologia.split(".", maxsplit=1)[0]


def _outcome_class(estado: str) -> str | None:
    if estado in _APPROVED:
        return "approved"
    if estado in _REJECTED:
        return "rejected"
    return None


_POINT_TEXT = re.compile(r"POINT\s*\(\s*(-?[\d.]+)\s+(-?[\d.]+)\s*\)", re.IGNORECASE)


def coordinates(candidate: Expediente) -> tuple[float | None, float | None]:
    """The row's surveyed point as ``(lon, lat)``, or ``(None, None)`` when it has none.

    Decode the point: a WKB element once reloaded from the database, or the EWKT string a
    not-yet-refreshed in-memory row still carries. Avoids a shapely dependency either way.
    Only ``surveyed`` points count: a placeholder is a whole-degree guess, not a location.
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


def _comuna_matches(subject_comuna: str, comunas_text: str) -> bool:
    """Comuna names differ in case and accents across sources (INE upper case, SEIA title case):
    compare them in the normalised form the territory adapters match on (``hif_db.text.name_key``)."""
    return name_key(subject_comuna) == name_key(comunas_text)


def _location_points(subject: Subject, candidate: Expediente) -> tuple[int, str | None]:
    if (
        subject.comuna is not None
        and candidate.comunas_text is not None
        and _comuna_matches(subject.comuna, candidate.comunas_text)
    ):
        return weights.SAME_COMUNA, "misma comuna"
    if subject.lon is not None and subject.lat is not None:
        lon, lat = coordinates(candidate)
        if lon is not None and lat is not None:
            if subject.id_expediente is None:
                # Query subject: real distance bands around the clicked point (HIF-170).
                km = distance_km(subject.lon, subject.lat, lon, lat)
                if km <= _PROXIMITY_NEAR_KM:
                    return weights.PROXIMITY_NEAR, f"a menos de {int(_PROXIMITY_NEAR_KM)} km del punto consultado"
                if km <= _PROXIMITY_MID_KM:
                    return weights.PROXIMITY_MID, f"a menos de {int(_PROXIMITY_MID_KM)} km del punto consultado"
            elif subject.comuna is None and (
                abs(subject.lon - lon) < _GEO_PROXIMITY_DEGREES and abs(subject.lat - lat) < _GEO_PROXIMITY_DEGREES
            ):
                return weights.SAME_COMUNA, "misma comuna (por proximidad geográfica)"
    if subject.region is not None and candidate.region_label is not None and subject.region == candidate.region_label:
        return weights.SAME_REGION, "misma región"
    return 0, None


def _tipology_points(subject: Subject, candidate: Expediente) -> tuple[int, str | None]:
    if subject.letra_tipologia is None or candidate.typology_letter is None:
        return 0, None
    if subject.letra_tipologia == candidate.typology_letter:
        return weights.TIPOLOGY_EXACT, "misma tipología exacta"
    if _letter(subject.letra_tipologia) == _letter(candidate.typology_letter):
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
    subject_class = _outcome_class(subject.estado)
    candidate_class = _outcome_class(candidate.listing_status)
    if subject_class is not None and subject_class == candidate_class:
        return weights.SAME_OUTCOME_CLASS, "misma clase de resultado"
    return 0, None


def _year_diff(subject: Subject, candidate: Expediente) -> int | None:
    if subject.fecha_presentacion is None or candidate.filed_on is None:
        return None
    return abs(subject.fecha_presentacion.year - candidate.filed_on.year)


def _year_points(subject: Subject, candidate: Expediente) -> tuple[int, str | None]:
    diff = _year_diff(subject, candidate)
    if diff is None:
        return 0, None
    if diff <= _YEAR_CLOSE_MAX_DIFF:
        return weights.YEAR_CLOSE, "año de presentación cercano (≤1 año)"
    if diff <= _YEAR_NEAR_MAX_DIFF:
        return weights.YEAR_NEAR, "año de presentación similar (≤3 años)"
    return 0, None


def _cost_points(subject: Subject, candidate: Expediente) -> tuple[int, str | None]:
    if (
        subject.inversion_us is None
        or candidate.investment_usd is None
        or subject.inversion_us <= 0
        or candidate.investment_usd <= 0
    ):
        return 0, None
    ratio = max(subject.inversion_us, candidate.investment_usd) / min(subject.inversion_us, candidate.investment_usd)
    if ratio <= _COST_CLOSE_MAX_RATIO:
        return weights.COST_CLOSE, "inversión similar (factor ≤2)"
    if ratio <= _COST_NEAR_MAX_RATIO:
        return weights.COST_NEAR, "inversión parecida (factor ≤4)"
    return 0, None


def score_candidate(subject: Subject, candidate: Expediente) -> ScoredSimilar:
    points_and_reasons = (
        _tipology_points(subject, candidate),
        _location_points(subject, candidate),
        _instrument_points(subject, candidate),
        _status_points(subject, candidate),
        _year_points(subject, candidate),
        _cost_points(subject, candidate),
    )
    score = sum(points for points, _ in points_and_reasons)
    reasons = tuple(reason for _, reason in points_and_reasons if reason is not None)
    return ScoredSimilar(id_expediente=str(candidate.seia_id), score=score, reasons=reasons)


def _same_comuna(subject: Subject, candidate: Expediente) -> bool:
    return (
        subject.comuna is not None
        and candidate.comunas_text is not None
        and _comuna_matches(subject.comuna, candidate.comunas_text)
    )


def _same_region(subject: Subject, candidate: Expediente) -> bool:
    return (
        subject.region is not None and candidate.region_label is not None and subject.region == candidate.region_label
    )


def _exact_tipology(subject: Subject, candidate: Expediente) -> bool:
    return (
        subject.letra_tipologia is not None
        and candidate.typology_letter is not None
        and subject.letra_tipologia == candidate.typology_letter
    )


def _same_tipology_letter(subject: Subject, candidate: Expediente) -> bool:
    return (
        subject.letra_tipologia is not None
        and candidate.typology_letter is not None
        and _letter(subject.letra_tipologia) == _letter(candidate.typology_letter)
    )


_StagePredicate = Callable[[Subject, Expediente], bool]

_STAGE_FILTERS: tuple[tuple[int, tuple[str, ...], _StagePredicate], ...] = (
    (1, (), lambda s, c: _same_comuna(s, c) and _exact_tipology(s, c)),
    (2, ("comuna",), lambda s, c: _same_region(s, c) and _exact_tipology(s, c)),
    (3, ("comuna", "region"), _exact_tipology),
    (4, ("comuna", "region", "tipologia exacta"), _same_tipology_letter),
)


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
    rows = session.scalars(select(Expediente)).all()
    candidates = [row for row in rows if str(row.seia_id) != subject.id_expediente]

    best_stage = 4
    best_widened: tuple[str, ...] = ("comuna", "region", "tipologia exacta")
    best_matches: list[Expediente] = []
    for stage, widened, predicate in _STAGE_FILTERS:
        matches = [c for c in candidates if predicate(subject, c)]
        best_stage, best_widened, best_matches = stage, widened, matches
        if len(matches) >= min_results:
            break

    if not best_matches:
        return (), MatchCoverage(
            stage=best_stage,
            widened=_effective_widened(subject, best_widened),
            considered=len(candidates),
            note="ningún proyecto comparable en el inventario",
        )

    scored = [score_candidate(subject, candidate) for candidate in best_matches]
    year_diffs = {s.id_expediente: _year_diff_by_id(subject, best_matches, s.id_expediente) for s in scored}
    distances = {s.id_expediente: _distance_by_id(subject, best_matches, s.id_expediente) for s in scored}
    # Ties break by presentation-year gap, then — for query subjects only — by closeness to
    # the subject's point (nearer first; a candidate without coordinates sorts last), and
    # only then by id (HIF-170).
    scored.sort(key=lambda s: (-s.score, year_diffs[s.id_expediente] or 0, distances[s.id_expediente], s.id_expediente))
    limited = tuple(scored[:limit])
    return limited, MatchCoverage(
        stage=best_stage,
        widened=_effective_widened(subject, best_widened),
        considered=len(best_matches),
        note=_coverage_note(subject, best_stage, len(best_matches)),
    )


def _year_diff_by_id(subject: Subject, candidates: list[Expediente], id_expediente: str) -> int | None:
    for candidate in candidates:
        if str(candidate.seia_id) == id_expediente:
            return _year_diff(subject, candidate)
    return None


def _distance_by_id(subject: Subject, candidates: list[Expediente], id_expediente: str) -> float:
    """Km from the subject's point to the candidate; ``inf`` when either side has no coordinates,
    so a geo-less candidate never beats a located one on a tie. Distance breaks ties only for
    query subjects (HIF-170): an expediente subject keeps the year-then-id order it always had."""
    if subject.id_expediente is not None or subject.lon is None or subject.lat is None:
        return math.inf
    for candidate in candidates:
        if str(candidate.seia_id) == id_expediente:
            lon, lat = coordinates(candidate)
            if lon is None or lat is None:
                return math.inf
            return distance_km(subject.lon, subject.lat, lon, lat)
    return math.inf
