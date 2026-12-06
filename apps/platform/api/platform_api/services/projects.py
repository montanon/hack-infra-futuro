"""Projects for the map: the groups near a point, and one group with its expedientes and territory.
Placeholder points are never treated as locations (``docs/data/seia-seed.md``)."""

from sqlalchemy.orm import Session

from hif_db.repositories import NearbyProject, ProjectGroup, ProjectGroupQueries

MAX_RADIUS_M = 200_000
MAX_PAGE = 100


class ProjectNotFoundError(LookupError):
    """No project has the id; the API maps it to 404."""


def near(session: Session, *, lon: float, lat: float, radius_m: float, limit: int) -> list[NearbyProject]:
    return ProjectGroupQueries(session).near(lon, lat, radius_m, limit=limit)


def get(session: Session, project_id: int) -> ProjectGroup:
    """The project's group; a project folded into another answers with the one it was folded into."""
    group = ProjectGroupQueries(session).group(project_id)
    if group is None:
        raise ProjectNotFoundError(f"no project {project_id}")
    return group
