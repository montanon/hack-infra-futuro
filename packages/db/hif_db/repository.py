"""The base every repository builds on: typed reads, adds and idempotent upserts for one SQLModel table.

A repository takes a session and never commits: the caller's ``DatabaseService.transaction()`` block does,
so several repositories can change data in one transaction.

Upserts key on the model's natural key (a full, non-partial unique constraint over ``natural_key``)
and never overwrite ``insert_only`` columns. When the table has ``content_sha256``, a row whose hash
did not change is left alone, so re-running an unchanged import writes nothing.
"""

from collections.abc import Iterable
from dataclasses import dataclass
from typing import Any, ClassVar

from sqlalchemy import ColumnElement, Select, Table, func, literal_column, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session
from sqlalchemy.sql.dml import ReturningInsert
from sqlmodel import SQLModel

from hif_db import spatial

CONTENT_HASH = "content_sha256"
UPDATED_AT = "updated_at"
# Postgres takes at most 65535 bind parameters per statement; batches are split to stay under it.
MAX_BIND_PARAMS = 65_535


@dataclass(frozen=True)
class UpsertResult:
    inserted: int
    updated: int
    unchanged: int


class BaseRepository[ModelT: SQLModel]:
    model: type[ModelT]
    natural_key: ClassVar[tuple[str, ...]] = ()
    insert_only: ClassVar[frozenset[str]] = frozenset({"id", "created_at"})
    # The geography column the spatial helpers query (a GiST-indexed geography(...,4326)), if any.
    geo_column: ClassVar[str | None] = None

    def __init__(self, session: Session) -> None:
        self.session = session

    # ── reads ────────────────────────────────────────────────────────────────────

    def get(self, id_: Any) -> ModelT | None:
        return self.session.get(self.model, id_)

    def get_many(self, ids: Iterable[Any]) -> list[ModelT]:
        """The rows with these ids, in id order; missing ids are skipped."""
        wanted = list(ids)
        if not wanted:
            return []
        pk = self._pk()
        return list(self.session.scalars(select(self.model).where(pk.in_(wanted)).order_by(pk)))

    def get_by_key(self, **key: Any) -> ModelT | None:
        """The row with this natural key, given as keyword arguments (all of its columns)."""
        if set(key) != set(self._natural_key()):
            raise ValueError(f"give exactly the natural key {self.natural_key}, got {tuple(key)}")
        table = self._table()
        where = [table.c[name] == value for name, value in key.items()]
        return self.session.scalars(select(self.model).where(*where)).one_or_none()

    def page(self, limit: int, offset: int = 0) -> list[ModelT]:
        """One page of rows in id order."""
        if limit < 1:
            raise ValueError(f"limit must be at least 1, got {limit}")
        if offset < 0:
            raise ValueError(f"offset must not be negative, got {offset}")
        stmt = select(self.model).order_by(self._pk()).limit(limit).offset(offset)
        return list(self.session.scalars(stmt))

    # ── spatial ──────────────────────────────────────────────────────────────────

    def within_radius(
        self, lon: float, lat: float, radius_m: float, *, limit: int, where: Iterable[ColumnElement[bool]] = ()
    ) -> list[tuple[ModelT, float]]:
        """Rows within ``radius_m`` metres of the point, nearest first (ties by id), with their distance in metres."""
        rows = self.session.execute(self.within_radius_stmt(lon, lat, radius_m, limit=limit, where=where))
        return [(obj, float(distance)) for obj, distance in rows]

    def within_radius_stmt(
        self,
        lon: float,
        lat: float,
        radius_m: float,
        *,
        limit: int | None,
        where: Iterable[ColumnElement[bool]] = (),
    ) -> Select[ModelT, float]:
        """The query behind ``within_radius``; ``limit=None`` to compose it (group, join) before limiting."""
        spatial.check_point(lon, lat)
        spatial.check_positive("radius_m", radius_m)
        geog, here = self._geo(), spatial.point(lon, lat)
        # Order by the distance it reports (the spheroid), not by <-> (a sphere): the two disagree by up
        # to about 0.5%, which would make the list non-monotonic. ST_DWithin still uses the index.
        distance = func.ST_Distance(geog, here)
        stmt = (
            select(self.model, distance.label("distance_m"))
            .where(func.ST_DWithin(geog, here, radius_m), *where)
            .order_by(distance, self._pk())
        )
        return self._limited(stmt, limit)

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
        return list(self.session.scalars(self.in_bbox_stmt(west, south, east, north, limit=limit, where=where)))

    def in_bbox_stmt(
        self,
        west: float,
        south: float,
        east: float,
        north: float,
        *,
        limit: int | None,
        where: Iterable[ColumnElement[bool]] = (),
    ) -> Select[ModelT]:
        """The query behind ``in_bbox``; ``limit=None`` to compose it before limiting. The box's edges are
        geodesic (see ``hif_db.spatial``)."""
        spatial.check_box(west, south, east, north)
        area = spatial.box(west, south, east, north)
        stmt = select(self.model).where(func.ST_Intersects(self._geo(), area), *where).order_by(self._pk())
        return self._limited(stmt, limit)

    @staticmethod
    def _limited[S: Select[*tuple[Any, ...]]](stmt: S, limit: int | None) -> S:
        if limit is None:
            return stmt
        spatial.check_limit(limit)
        return stmt.limit(limit)

    # ── writes ───────────────────────────────────────────────────────────────────

    def add(self, obj: ModelT) -> ModelT:
        """Stage a new row and flush it, so its id is set. The surrounding transaction() block commits."""
        self.session.add(obj)
        self.session.flush()
        return obj

    def upsert(self, obj: ModelT) -> ModelT:
        """Insert the row, or update the stored row with the same natural key; return the stored row."""
        self.upsert_many([obj])
        stored = self.get_by_key(**{name: getattr(obj, name) for name in self._natural_key()})
        if stored is None:  # pragma: no cover - the upsert above guarantees the row exists
            raise LookupError(f"{self.model.__name__} vanished after its upsert")
        return stored

    def upsert_many(self, objs: Iterable[ModelT]) -> UpsertResult:
        """Insert new rows and update changed ones, by natural key, and count what happened.

        A batch must not repeat a natural key: Postgres cannot update one row twice in a statement.
        """
        rows = [self._values(obj) for obj in objs]
        if not rows:
            return UpsertResult(inserted=0, updated=0, unchanged=0)
        self._refuse_repeated_keys(rows)
        inserted = updated = 0
        per_batch = max(1, MAX_BIND_PARAMS // len(rows[0]))
        for start in range(0, len(rows), per_batch):
            flags = [row[0] for row in self.session.execute(self._upsert_stmt(rows[start : start + per_batch]))]
            inserted += sum(flags)
            updated += len(flags) - sum(flags)
        # The rows in the session's identity map are now stale; reload them on next access.
        self.session.expire_all()
        return UpsertResult(inserted=inserted, updated=updated, unchanged=len(rows) - inserted - updated)

    # ── internals ────────────────────────────────────────────────────────────────

    def _upsert_stmt(self, rows: list[dict[str, Any]]) -> ReturningInsert[bool]:
        table = self._table()
        stmt = insert(table).values(rows)
        skip = self.insert_only | set(self._natural_key()) | {c.key for c in table.primary_key}
        assignments: dict[str, Any] = {c.key: stmt.excluded[c.key] for c in table.columns if c.key not in skip}
        if UPDATED_AT in assignments:
            assignments[UPDATED_AT] = func.now()
        where = None
        if CONTENT_HASH in table.c:
            where = table.c[CONTENT_HASH].is_distinct_from(stmt.excluded[CONTENT_HASH])
        # xmax is 0 on a freshly inserted row version and non-zero on an updated one.
        inserted = (literal_column("xmax") == literal_column("0")).label("inserted")
        if not assignments:
            return stmt.on_conflict_do_nothing(index_elements=list(self.natural_key)).returning(inserted)
        return stmt.on_conflict_do_update(
            index_elements=list(self.natural_key), set_=assignments, where=where
        ).returning(inserted)

    def _values(self, obj: ModelT) -> dict[str, Any]:
        """The row's column values. A surrogate primary key always comes from the database; a natural one
        (part of ``natural_key``, such as a comuna's code) is sent like any other key column."""
        table = self._table()
        surrogate = {c.key for c in table.primary_key} - set(self.natural_key)
        return {c.key: getattr(obj, c.key) for c in table.columns if c.key not in surrogate}

    def _refuse_repeated_keys(self, rows: list[dict[str, Any]]) -> None:
        names = self._natural_key()
        seen: set[tuple[Any, ...]] = set()
        for row in rows:
            key = tuple(row[name] for name in names)
            if key in seen:
                raise ValueError(f"natural key {dict(zip(names, key, strict=True))} appears twice in one batch")
            seen.add(key)

    def _natural_key(self) -> tuple[str, ...]:
        if not self.natural_key:
            raise TypeError(f"{type(self).__name__} must set natural_key to use it")
        return self.natural_key

    def _table(self) -> Table:
        table = getattr(self.model, "__table__", None)
        if not isinstance(table, Table):  # pragma: no cover - SQLModel table models always have one
            raise TypeError(f"{self.model.__name__} is not a table model")
        return table

    def _geo(self) -> Any:
        if self.geo_column is None:
            raise TypeError(f"{type(self).__name__} must set geo_column to use the spatial helpers")
        return self._table().c[self.geo_column]

    def _pk(self) -> Any:
        (pk,) = self._table().primary_key.columns
        return pk
