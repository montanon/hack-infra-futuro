"""Building blocks for spatial queries on a geography column.

Only the query's parameters are cast to geography, never the column: the column keeps its plain
GiST index usable. Coordinates are WGS 84 degrees (EPSG:4326), longitude first.
"""

from typing import Any

from geoalchemy2 import Geography
from sqlalchemy import cast, func

WGS84 = 4326
MAX_LON = 180.0
MAX_LAT = 90.0


def check_point(lon: float, lat: float) -> None:
    if not -MAX_LON <= lon <= MAX_LON:
        raise ValueError(f"longitude must be within -180..180, got {lon}")
    if not -MAX_LAT <= lat <= MAX_LAT:
        raise ValueError(f"latitude must be within -90..90, got {lat}")


def check_box(west: float, south: float, east: float, north: float) -> None:
    check_point(west, south)
    check_point(east, north)
    if west >= east:
        raise ValueError(
            f"west ({west}) must be less than east ({east}); boxes across the antimeridian are not supported"
        )
    if south >= north:
        raise ValueError(f"south ({south}) must be less than north ({north})")


def check_positive(name: str, value: float) -> None:
    if value <= 0:
        raise ValueError(f"{name} must be positive, got {value}")


def check_limit(limit: int) -> None:
    if limit < 1:
        raise ValueError(f"limit must be at least 1, got {limit}")


def point(lon: float, lat: float) -> Any:
    """``ST_SetSRID(ST_MakePoint(lon, lat), 4326)::geography``."""
    return cast(func.ST_SetSRID(func.ST_MakePoint(lon, lat), WGS84), Geography(srid=WGS84))


def box(west: float, south: float, east: float, north: float) -> Any:
    """``ST_MakeEnvelope(west, south, east, north, 4326)::geography``."""
    return cast(func.ST_MakeEnvelope(west, south, east, north, WGS84), Geography(srid=WGS84))
