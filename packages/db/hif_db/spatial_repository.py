"""Spatial queries for a repository whose table has a location: within a radius, nearest first, and in a
bounding box, on a GiST-indexed ``geography(...,4326)`` column. Only the parameters are cast, never the
column, so the plain index applies.

A repository opts in by extending ``SpatialRepository`` and naming its column; a table without one keeps
``BaseRepository`` and has no spatial methods at all, so the mistake does not type-check.
"""

from collections.abc import Iterable
from typing import Any, ClassVar

from sqlalchemy import ColumnElement, Select, func, select
from sqlmodel import SQLModel

from hif_db import spatial
from hif_db.repository import BaseRepository


class SpatialRepository[ModelT: SQLModel](BaseRepository[ModelT]):
    # The geography column the queries use. Every concrete subclass names it.
    geo_column: ClassVar[str]

    def __init_subclass__(cls, **kwargs: Any) -> None:
        super().__init_subclass__(**kwargs)
        if "model" not in cls.__dict__:
            return  # an abstract layer; its concrete subclasses are checked
        # Each table names its own column: an inherited one would query another table's column.
        column = cls.__dict__.get("geo_column")
        if not isinstance(column, str):
            raise TypeError(f"{cls.__name__} must name its geography column in geo_column")
        if column not in cls._table().c:
            raise TypeError(f"{cls.__name__}.geo_column {column!r} is not a column of {cls.model.__name__}")

    def within_radius(
        self, lon: float, lat: float, radius_m: float, *, limit: int, where: Iterable[ColumnElement[bool]] = ()
    ) -> list[tuple[ModelT, float]]:
        """Rows within ``radius_m`` metres of the point, nearest first (ties by id), with their distance in metres."""
        spatial.check_limit(limit)
        rows = self.session.execute(self.within_radius_stmt(lon, lat, radius_m, where=where).limit(limit))
        return [(obj, float(distance)) for obj, distance in rows]

    def within_radius_stmt(
        self,
        lon: float,
        lat: float,
        radius_m: float,
        *,
        where: Iterable[ColumnElement[bool]] = (),
    ) -> Select[ModelT, float]:
        """The query behind ``within_radius``, unlimited, to compose (group, join) before limiting."""
        spatial.check_point(lon, lat)
        spatial.check_positive("radius_m", radius_m)
        geog, here = self._geo(), spatial.point(lon, lat)
        # Order by the distance it reports (the spheroid), not by <-> (a sphere): the two disagree by up
        # to about 0.5%, which would make the list non-monotonic. ST_DWithin still uses the index.
        distance = func.ST_Distance(geog, here)
        return (
            select(self.model, distance.label("distance_m"))
            .where(func.ST_DWithin(geog, here, radius_m), *where)
            .order_by(distance, self._pk())
        )

    def in_bbox(
        self,
        west: float,
        south: float,
        east: float,
        north: float,
        *,
        limit: int,
        where: Iterable[ColumnElement[bool]] = (),
    ) -> list[ModelT]:
        """Rows inside the box (degrees, west < east, south < north), in id order: one map view.

        The result stops at ``limit`` without saying so: ask for one more row than you show to know
        whether the view was cut."""
        spatial.check_limit(limit)
        return list(self.session.scalars(self.in_bbox_stmt(west, south, east, north, where=where).limit(limit)))

    def in_bbox_stmt(
        self,
        west: float,
        south: float,
        east: float,
        north: float,
        *,
        where: Iterable[ColumnElement[bool]] = (),
    ) -> Select[ModelT]:
        """The query behind ``in_bbox``, unlimited, to compose before limiting. The box's edges are
        geodesic (see ``hif_db.spatial``)."""
        spatial.check_box(west, south, east, north)
        area = spatial.box(west, south, east, north)
        return select(self.model).where(func.ST_Intersects(self._geo(), area), *where).order_by(self._pk())

    def _geo(self) -> Any:
        return self._table().c[self.geo_column]
