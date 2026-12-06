"""Projects for the map: the groups near a point, and one group with its expedientes and territory.
Placeholder points are never treated as locations (``docs/data/seia-seed.md``)."""

from dataclasses import dataclass

from sqlalchemy.orm import Session

from hif_db.repositories import MapPoint, NearbyProject, ProjectGroup, ProjectGroupQueries

MAX_RADIUS_M = 200_000
MAX_PAGE = 100
# Enough for every surveyed project in Chile in one view; past it the answer says it was cut instead of
# growing without bound.
MAX_MAP_POINTS = 40_000


class ProjectNotFoundError(LookupError):
    """No project has the id; the API maps it to 404."""


def near(session: Session, *, lon: float, lat: float, radius_m: float, limit: int) -> list[NearbyProject]:
    return ProjectGroupQueries(session).near(lon, lat, radius_m, limit=limit)


@dataclass(frozen=True)
class MapView:
    points: list[MapPoint]  # up to the limit
    truncated: bool  # more groups were inside than the limit
    offshore: int  # expedientes inside whose point lies off the territory, never drawn (HIF-144)


def in_box(session: Session, *, west: float, south: float, east: float, north: float, limit: int) -> MapView:
    """The groups inside the box, up to ``limit``, whether more were left out, and how many points at sea."""
    queries = ProjectGroupQueries(session)
    found = queries.in_box(west, south, east, north, limit=limit + 1)
    return MapView(found[:limit], len(found) > limit, queries.offshore_in_box(west, south, east, north))


def inventory_version(session: Session) -> str:
    """Changes whenever the inventory does; cheap (a few ms), so a cached map answer is checked per request."""
    return ProjectGroupQueries(session).inventory_version()


def get(session: Session, project_id: int) -> ProjectGroup:
    """The project's group; a project folded into another answers with the one it was folded into."""
    group = ProjectGroupQueries(session).group(project_id)
    if group is None:
        raise ProjectNotFoundError(f"no project {project_id}")
    return group
