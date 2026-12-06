"""Read queries over project groups. A project folded into another (``merged_into_id``) is one group with
it; the group's id is the root's (``coalesce(merged_into_id, id)``), and one group is one row in a list,
however many expedientes it has."""

from dataclasses import dataclass
from datetime import date

from geoalchemy2 import Geometry
from sqlalchemy import ColumnElement, Select, cast, func, select
from sqlalchemy.dialects.postgresql import distinct_on
from sqlalchemy.orm import Session, aliased
from sqlmodel import col

from hif_db import spatial
from hif_db.models import Comuna, Expediente, ExpedienteComuna, Project, Region
from hif_db.repositories.project import MAX_PAGE, SURVEYED, ExpedienteRepository


@dataclass(frozen=True)
class NearbyProject:
    """A group within the radius, by its nearest surveyed expediente."""

    project: Project  # the group's root
    expediente: Expediente
    distance_m: float
    lon: float
    lat: float


@dataclass(frozen=True)
class MapPoint:
    """A group inside the box, at its newest surveyed expediente there."""

    project_id: int  # the group's root
    seia_id: int | None
    name: str
    lon: float
    lat: float
    instrument: str | None
    listing_status: str | None
    typology_name: str | None
    comunas_text: str | None
    filed_on: date | None


@dataclass(frozen=True)
class Located:
    expediente: Expediente
    lon_lat: tuple[float, float] | None  # only a surveyed point: a placeholder is not a location


@dataclass(frozen=True)
class ProjectGroup:
    project: Project  # the root
    expedientes: list[Located]  # newest filing first
    comunas: list[tuple[Comuna, Region]]  # by CUT


def group_id() -> ColumnElement[int]:
    return func.coalesce(col(Project.merged_into_id), col(Project.id))


class ProjectGroupQueries:
    def __init__(self, session: Session) -> None:
        self.session = session

    def near(self, lon: float, lat: float, radius_m: float, *, limit: int) -> list[NearbyProject]:
        """Groups with a surveyed expediente within ``radius_m`` metres, nearest first (ties by group id).
        Placeholder and missing points are never near anything."""
        spatial.check_point(lon, lat)
        spatial.check_positive("radius_m", radius_m)
        if not 1 <= limit <= MAX_PAGE:
            raise ValueError(f"limit must be within 1..{MAX_PAGE}, got {limit}")
        here = spatial.point(lon, lat)
        location = col(Expediente.location)
        distance = func.ST_Distance(location, here)
        gid = group_id()
        # One row per group, its nearest expediente: DISTINCT ON keeps the first row of each group.
        nearest = (
            select(gid.label("gid"), col(Expediente.id).label("eid"), distance.label("distance_m"))
            .join(Project, col(Project.id) == col(Expediente.project_id))
            .where(func.ST_DWithin(location, here, radius_m), SURVEYED)
            .ext(distinct_on(gid))
            .order_by(gid, distance, col(Expediente.id))
            .subquery()
        )
        root = aliased(Project)
        point = cast(location, Geometry)
        stmt = (
            select(root, Expediente, nearest.c.distance_m, func.ST_X(point), func.ST_Y(point))
            .join(Expediente, col(Expediente.id) == nearest.c.eid)
            .join(root, col(root.id) == nearest.c.gid)
            .order_by(nearest.c.distance_m, nearest.c.gid)
            .limit(limit)
        )
        return [
            NearbyProject(project, expediente, float(d), float(x), float(y))
            for project, expediente, d, x, y in self.session.execute(stmt)
        ]

    def locate(self, seia_id: int) -> Located | None:
        """The expediente with that e-SEIA id, with its point when surveyed; None when absent."""
        point = cast(col(Expediente.location), Geometry)
        row = self.session.execute(
            select(Expediente, func.ST_X(point), func.ST_Y(point)).where(col(Expediente.seia_id) == seia_id)
        ).first()
        if row is None:
            return None
        expediente, x, y = row
        return Located(
            expediente,
            (float(x), float(y)) if expediente.location_quality == "surveyed" else None,
        )

    def in_box(self, west: float, south: float, east: float, north: float, *, limit: int) -> list[MapPoint]:
        """Groups with a surveyed expediente inside the box (HIF-67's ``in_bbox``), one point each, in group
        order: a map view. Like ``in_bbox`` it stops at ``limit`` silently; ask for one more to know."""
        spatial.check_limit(limit)
        spatial.check_box(west, south, east, north)
        gid = group_id()
        point = cast(col(Expediente.location), Geometry)
        # Only the columns a map point carries, no entity per row. The newest filing of each group is picked
        # here and not by DISTINCT ON: sorting 30k wide rows in the database costs more than one pass in Python.
        stmt = select(
            gid.label("gid"),
            col(Expediente.id),
            col(Expediente.filed_on),
            col(Expediente.seia_id),
            col(Expediente.name),
            func.ST_X(point),
            func.ST_Y(point),
            col(Expediente.instrument),
            col(Expediente.listing_status),
            col(Expediente.typology_name),
            col(Expediente.comunas_text),
        ).where(
            func.ST_Intersects(col(Expediente.location), spatial.box(west, south, east, north)),
            SURVEYED,
            col(Project.id) == col(Expediente.project_id),
        )
        newest: dict[int, tuple[tuple[bool, int, int], MapPoint]] = {}
        for g, eid, filed, sid, n, x, y, i, ls, t, c in self.session.execute(stmt):
            rank = (filed is None, -filed.toordinal() if filed is not None else 0, eid)  # newest first, then id
            kept = newest.get(g)
            if kept is None or rank < kept[0]:
                newest[g] = (rank, MapPoint(g, sid, n, float(x), float(y), i, ls, t, c, filed))
        return [newest[g][1] for g in sorted(newest)[:limit]]

    def inventory_version(self) -> str:
        """A cheap token that changes whenever an expediente or a project is added, removed or changed
        (``updated_at`` moves on every real change): the key a cached map answer is valid for."""
        row = self.session.execute(
            select(
                select(func.count()).select_from(Expediente).scalar_subquery(),
                select(func.max(col(Expediente.updated_at))).scalar_subquery(),
                select(func.count()).select_from(Project).scalar_subquery(),
                select(func.max(col(Project.updated_at))).scalar_subquery(),
            )
        ).one()
        return "|".join(str(v) for v in row)

    def offshore_in_box(self, west: float, south: float, east: float, north: float) -> int:
        """How many groups have a point inside the box graded offshore (HIF-144) and none drawn there: the
        projects the map leaves out, counted so it can say so."""
        repo = ExpedienteRepository(self.session)

        def groups(quality: ColumnElement[bool]) -> Select[int]:
            inside = aliased(Expediente, repo.in_bbox_stmt(west, south, east, north, where=[quality]).subquery())
            return select(group_id()).join(inside, col(inside.project_id) == col(Project.id))

        at_sea = groups(col(Expediente.location_quality) == "offshore").except_(groups(SURVEYED)).subquery()
        return self.session.scalar(select(func.count()).select_from(at_sea)) or 0

    def group(self, project_id: int) -> ProjectGroup | None:
        """The group the project belongs to (a folded project resolves to its root), or None if no project
        has that id."""
        found = self.session.get(Project, project_id)
        if found is None:
            return None
        root = found if found.merged_into_id is None else self.session.get_one(Project, found.merged_into_id)
        members = select(col(Project.id)).where(group_id() == root.id)
        point = cast(col(Expediente.location), Geometry)
        expedientes = self.session.execute(
            select(Expediente, func.ST_X(point), func.ST_Y(point))
            .where(col(Expediente.project_id).in_(members))
            .order_by(col(Expediente.filed_on).desc().nulls_last(), col(Expediente.id))
        ).all()
        listed = (
            select(col(ExpedienteComuna.comuna_cut))
            .join(Expediente, col(Expediente.id) == col(ExpedienteComuna.expediente_id))
            .where(col(Expediente.project_id).in_(members))
        )
        comunas = self.session.execute(
            select(Comuna, Region)
            .join(Region, col(Region.code) == col(Comuna.region_code))
            .where(col(Comuna.cut).in_(listed))
            .order_by(col(Comuna.cut))
        ).all()
        located = [
            Located(e, (float(x), float(y)) if e.location_quality == "surveyed" else None) for e, x, y in expedientes
        ]
        return ProjectGroup(root, located, [(c, r) for c, r in comunas])
