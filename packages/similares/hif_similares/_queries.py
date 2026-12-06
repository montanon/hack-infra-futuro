"""SQL and PostGIS candidate queries for ``hif_similares.matching`` (HIF-197)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from geoalchemy2 import Geometry
from sqlalchemy import ColumnElement, and_, case, cast, exists, func, or_, select
from sqlalchemy.orm import Session
from sqlmodel import col

from hif_db import spatial
from hif_db.models import Comuna, Expediente, ExpedienteComuna
from hif_db.repositories.project import SURVEYED
from hif_db.repositories.territory import ComunaAliasRepository
from hif_db.text import name_key

if TYPE_CHECKING:
    from hif_similares.matching import Subject

PROXIMITY_NEAR_KM = 10.0  # strong: closer than most comunas are wide (HIF-170)
PROXIMITY_MID_KM = 50.0  # moderate: same corner of the region (HIF-170)
DEFAULT_WIDENED: tuple[str, ...] = ("comuna", "region", "tipologia exacta")

_METRES_PER_KM = 1000.0
_ACCENTED = "áéíóúüñàèìòùâêîôûãõÁÉÍÓÚÜÑÀÈÌÒÙÂÊÎÔÛÃÕ"
_ASCII = "aeiouunaeiouaeiouaoaeiouunaeiouaeiouao"


@dataclass(frozen=True)
class CandidateGeo:
    """PostGIS geometry and comuna facts computed in SQL for a candidate row."""

    lon: float | None
    lat: float | None
    same_comuna: bool
    within_near: bool = False
    within_mid: bool = False
    distance_m: float | None = None


def letter(letra_tipologia: str) -> str:
    return letra_tipologia.split(".", maxsplit=1)[0]


def surveyed_xy(exp: Expediente, x: float | None, y: float | None) -> tuple[float | None, float | None]:
    if exp.location_quality == "surveyed" and x is not None and y is not None:
        return float(x), float(y)
    return None, None


def fetch_subject_row(
    session: Session, seia_id: int
) -> tuple[Expediente, float | None, float | None, str | None] | None:
    """Load an expediente with PostGIS ``ST_X``/``ST_Y`` and its primary resolved comuna."""
    point = cast(col(Expediente.location), Geometry)
    resolved_comuna = (
        select(col(Comuna.name))
        .join(ExpedienteComuna, col(ExpedienteComuna.comuna_cut) == col(Comuna.cut))
        .where(col(ExpedienteComuna.expediente_id) == col(Expediente.id))
        .order_by(col(Comuna.cut))
        .limit(1)
        .scalar_subquery()
    )
    stmt = select(Expediente, func.ST_X(point), func.ST_Y(point), resolved_comuna).where(
        col(Expediente.seia_id) == seia_id
    )
    found = session.execute(stmt).first()
    if found is None:
        return None
    row, x, y, comuna_name = found
    lon, lat = surveyed_xy(row, x, y)
    return row, lon, lat, comuna_name


def same_comuna_sql(session: Session, subject_comuna: str) -> ColumnElement[bool]:
    """Match a candidate's comuna via resolved ``expediente_comuna`` CUTs first, falling back to
    ``comunas_text`` for rows whose comuna was not resolved against the INE table (HIF-197)."""
    key = name_key(subject_comuna)
    resolved = ComunaAliasRepository(session).comuna_for(key)
    keys = frozenset({key} if resolved is None else {key, resolved.name_key})
    lowered = func.translate(func.lower(col(Expediente.comunas_text)), _ACCENTED, _ASCII)
    normalised = func.btrim(func.regexp_replace(lowered, r"[^0-9a-z]+", " ", "g"))
    text_match = and_(col(Expediente.comunas_text).is_not(None), normalised.in_(keys))
    if resolved is None:
        return text_match
    linked = exists().where(
        col(ExpedienteComuna.expediente_id) == col(Expediente.id),
        col(ExpedienteComuna.comuna_cut) == resolved.cut,
    )
    return or_(linked, text_match)


def stage_specs(
    subject: Subject,
    letra_tipologia: str,
    comuna_expr: ColumnElement[bool] | None,
    *,
    min_results: int,
    limit: int,
) -> list[tuple[int, tuple[str, ...], list[ColumnElement[bool]], int]]:
    """Ordered SQL widening stages: ``(stage, widened, extra_where, stop_threshold)``."""
    exact = col(Expediente.typology_letter) == letra_tipologia
    family = letter(letra_tipologia)
    same_letter = or_(
        col(Expediente.typology_letter) == family,
        col(Expediente.typology_letter).startswith(f"{family}.", autoescape=True),
    )
    specs: list[tuple[int, tuple[str, ...], list[ColumnElement[bool]], int]] = []
    if comuna_expr is not None:
        specs.append((1, (), [comuna_expr, exact], min_results))
    if subject.region is not None:
        specs.append((2, ("comuna",), [col(Expediente.region_label) == subject.region, exact], min_results))
    geo_only = subject.id_expediente is None and (
        subject.comuna,
        subject.region,
        subject.estado,
        subject.fecha_presentacion,
    ) == (None, None, None, None)
    if geo_only and subject.lon is not None and subject.lat is not None:
        here = spatial.point(subject.lon, subject.lat)
        within_band = and_(SURVEYED, func.ST_DWithin(col(Expediente.location), here, PROXIMITY_MID_KM * _METRES_PER_KM))
        specs.append((3, ("comuna", "region"), [exact, within_band], max(min_results, limit)))
    specs.append((3, ("comuna", "region"), [exact], min_results))
    specs.append((4, DEFAULT_WIDENED, [same_letter], min_results))
    return specs


def fetch_candidates(
    session: Session,
    subject: Subject,
    filters: list[ColumnElement[bool]],
    comuna_expr: ColumnElement[bool],
) -> list[tuple[Expediente, CandidateGeo]]:
    """Fetch matching expedientes with PostGIS ``ST_X``/``ST_Y`` and proximity flags."""
    location = col(Expediente.location)
    point = cast(location, Geometry)
    if subject.lon is None or subject.lat is None:
        stmt = select(Expediente, func.ST_X(point), func.ST_Y(point), comuna_expr).where(*filters)
        out: list[tuple[Expediente, CandidateGeo]] = []
        for exp, x, y, sc in session.execute(stmt).all():
            lon, lat = surveyed_xy(exp, x, y)
            out.append((exp, CandidateGeo(lon, lat, bool(sc))))
        return out

    here = spatial.point(subject.lon, subject.lat)
    geo_stmt = select(
        Expediente,
        func.ST_X(point),
        func.ST_Y(point),
        comuna_expr,
        and_(SURVEYED, func.ST_DWithin(location, here, PROXIMITY_NEAR_KM * _METRES_PER_KM)),
        and_(SURVEYED, func.ST_DWithin(location, here, PROXIMITY_MID_KM * _METRES_PER_KM)),
        case((SURVEYED, func.ST_Distance(location, here)), else_=None),
    ).where(*filters)
    geo_out: list[tuple[Expediente, CandidateGeo]] = []
    for exp, x, y, sc, wn, wm, dist_m in session.execute(geo_stmt).all():
        lon, lat = surveyed_xy(exp, x, y)
        geo_out.append(
            (exp, CandidateGeo(lon, lat, bool(sc), bool(wn), bool(wm), float(dist_m) if dist_m is not None else None))
        )
    return geo_out
