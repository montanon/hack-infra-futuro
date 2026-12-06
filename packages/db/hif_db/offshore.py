"""Which points lie off Chile's territory (HIF-70's rule, in PostGIS; HIF-144).

The SEA's export puts some continental projects in the open Pacific: the second digit of the longitude is
corrupted (-76.x where -70.x is meant). A point is on territory when it is inside a comuna outline or
within ``BUFFER_M`` of one. The outlines include the island comunas, so Rapa Nui and Juan Fernández pass,
and fjord salmon farms and submarine cables are legitimately marine. The buffer is 100 km, not less,
because the INE outlines end at the coastline and the inner seas' aquaculture lies tens of kilometres from
the nearest edge. Every row of the corrupted-digit kind lies more than 120 km out.

Nothing is judged offshore when no outline is loaded: a point is never off a territory that is not there.
"""

from collections.abc import Iterable
from typing import Final

from geoalchemy2 import Geography
from sqlalchemy import BigInteger, Float, cast, column, exists, func, select, values
from sqlalchemy.orm import Session
from sqlmodel import col

from hif_db import spatial
from hif_db.models import Comuna

BUFFER_M: Final = 100_000
KM_PER_DEG_LAT: Final = 111.32
# The cosine floor keeps the candidate radius finite at the poles; it only widens the prefilter there.
MIN_COS: Final = 0.01
# The outlines are simplified once per query for the geodesic test: 0.005° (about 0.5 km) moves a distance
# by at most that, nothing against a 100 km buffer (the pipeline rasterised at 1.1 km), and the coastline
# comunas' millions of vertices made the exact test take minutes over the seed.
SIMPLIFY_DEG: Final = 0.005
# Points per query: three parameters each, under Postgres's 65,535.
CHUNK: Final = 5_000


def offshore(session: Session, points: Iterable[tuple[int, float, float]]) -> set[int]:
    """The keys of the ``(key, lon, lat)`` points that are neither inside a comuna nor within 100 km of one."""
    rows = list(points)
    if not rows or not session.scalar(select(exists().where(col(Comuna.geom).is_not(None)))):
        return set()
    return set().union(*(_offshore(session, rows[i : i + CHUNK]) for i in range(0, len(rows), CHUNK)))


def _offshore(session: Session, rows: list[tuple[int, float, float]]) -> set[int]:
    outlines = col(Comuna.geom)
    pts = values(column("key", BigInteger), column("lon", Float), column("lat", Float), name="pts").data(rows)
    here = func.ST_SetSRID(func.ST_MakePoint(pts.c.lon, pts.c.lat), spatial.WGS84)
    # Most points are inside a comuna: a planar, indexed test settles them first.
    inside = select(1).where(func.ST_Intersects(outlines, here)).exists()
    # Collapsed parts are kept: an islet smaller than the tolerance must not vanish from the buffer test.
    simple = func.ST_Simplify(outlines, SIMPLIFY_DEG, True)
    coast = (
        select(simple.label("planar"), cast(simple, Geography).label("geodesic"))
        .where(outlines.is_not(None))
        .cte("coast")
        .prefix_with("MATERIALIZED")
    )
    # 100 km in degrees of longitude at the point's latitude: never shorter than 100 km in any direction, so
    # this planar box test only narrows the candidates for the geodesic one.
    reach_deg = (BUFFER_M / 1000) / (KM_PER_DEG_LAT * func.greatest(func.cos(func.radians(pts.c.lat)), MIN_COS))
    near = (
        select(1)
        .where(
            coast.c.planar.op("&&")(func.ST_Expand(here, reach_deg)),
            func.ST_DWithin(coast.c.geodesic, cast(here, Geography), BUFFER_M),
        )
        .exists()
    )
    return set(session.scalars(select(pts.c.key).where(~inside, ~near)))
