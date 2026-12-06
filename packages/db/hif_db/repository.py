"""The base every repository builds on: typed reads, adds and idempotent upserts for one SQLModel table.

A repository takes a session and never commits: the caller's ``DatabaseService.transaction()`` block does,
so several repositories can change data in one transaction.

Upserts key on the model's natural key (a full, non-partial unique constraint over ``natural_key``)
and never overwrite ``insert_only`` columns. A row that did not change is left alone, so re-running an
unchanged import writes nothing and counts every row as unchanged:

- when the table has the ``hash_column`` (``content_sha256`` by default) and the row carries a hash,
  the hashes are compared;
- otherwise the columns the update would set are compared (``updated_at`` aside);
- a table whose every column is part of the key, or insert-only, has nothing to update: a conflict
  is a no-op.

``updated_at`` is set to ``now()`` only when a row really changes. A column the row leaves as ``None``
but the table fills with a server default (``created_at``, ``updated_at``, ``{}`` JSONB) is sent as
``DEFAULT``, so the default applies instead of a NULL.
"""

from collections.abc import Iterable
from dataclasses import dataclass
from typing import Any, ClassVar

from sqlalchemy import ColumnElement, Select, Table, and_, func, literal_column, or_, select, tuple_
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session
from sqlalchemy.sql.dml import ReturningInsert
from sqlalchemy.sql.elements import ColumnClause
from sqlmodel import SQLModel

from hif_db import spatial

UPDATED_AT = "updated_at"
# The SQL keyword DEFAULT, usable per row inside a multi-row VALUES list.
DEFAULT: ColumnClause[Any] = literal_column("DEFAULT")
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
    # The column holding the hash of a row's content. A table that has no such column is compared
    # column by column.
    hash_column: ClassVar[str] = "content_sha256"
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

    def one_by_key(self, **key: Any) -> ModelT:
        """The row with this natural key, for a caller that knows it is stored; raises ``LookupError``
        if it is not, instead of handing back a None the caller would have to check."""
        found = self.get_by_key(**key)
        if found is None:
            raise LookupError(f"no {self.model.__name__} with {key}")
        return found

    def page(self, limit: int, offset: int = 0) -> list[ModelT]:
        """One page of rows in id order."""
        if limit < 1:
            raise ValueError(f"limit must be at least 1, got {limit}")
        if offset < 0:
            raise ValueError(f"offset must not be negative, got {offset}")
        stmt = select(self.model).order_by(*self._order()).limit(limit).offset(offset)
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
        """Stage a new row and flush it, so the keys the database generates are set. The surrounding
        transaction() block commits."""
        self.session.add(obj)
        self.session.flush()
        unset = [c.key for c in self._table().primary_key if getattr(obj, c.key) is None]
        if unset:
            raise RuntimeError(f"{self.model.__name__} has no {unset} after the flush")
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
        return self._write(objs, update=True)

    def insert_missing(self, objs: Iterable[ModelT]) -> UpsertResult:
        """Insert the rows whose natural key is not stored yet; never touch a stored row. For a source
        that only fills gaps another, authoritative source left (the KMZ after the snapshot)."""
        return self._write(objs, update=False)

    # ── internals ────────────────────────────────────────────────────────────────

    def _write(self, objs: Iterable[ModelT], *, update: bool) -> UpsertResult:
        rows = [self._values(obj) for obj in objs]
        if not rows:
            return UpsertResult(inserted=0, updated=0, unchanged=0)
        self._refuse_repeated_keys(rows)
        inserted = updated = 0
        per_batch = max(1, MAX_BIND_PARAMS // len(rows[0]))
        for start in range(0, len(rows), per_batch):
            stmt = self._upsert_stmt(rows[start : start + per_batch], update=update)
            flags = [row[0] for row in self.session.execute(stmt)]
            inserted += sum(flags)
            updated += len(flags) - sum(flags)
        # The rows in the session's identity map are now stale; reload them on next access.
        self.session.expire_all()
        return UpsertResult(inserted=inserted, updated=updated, unchanged=len(rows) - inserted - updated)

    def _upsert_stmt(self, rows: list[dict[str, Any]], *, update: bool = True) -> ReturningInsert[bool]:
        table = self._table()
        stmt = insert(table).values(rows)
        # xmax is 0 on a freshly inserted row version and non-zero on an updated one.
        inserted = (literal_column("xmax") == literal_column("0")).label("inserted")
        skip = self.insert_only | set(self._natural_key()) | {c.key for c in table.primary_key} | {UPDATED_AT}
        content = [c.key for c in table.columns if c.key not in skip]
        if not update or not content:
            return stmt.on_conflict_do_nothing(index_elements=list(self.natural_key)).returning(inserted)
        assignments: dict[str, Any] = {key: stmt.excluded[key] for key in content}
        if UPDATED_AT in table.c and UPDATED_AT not in self.insert_only:
            assignments[UPDATED_AT] = func.now()
        # The hash itself is not content: a row without one is compared on everything else.
        compared = [k for k in content if k != self.hash_column] or content
        changed = tuple_(*(table.c[k] for k in compared)).is_distinct_from(
            tuple_(*(stmt.excluded[k] for k in compared))
        )
        if self.hash_column in table.c:
            stored, given = table.c[self.hash_column], stmt.excluded[self.hash_column]
            # Compare hashes when the row brings one; a row without a hash is compared by its columns.
            changed = or_(and_(given.is_not(None), stored.is_distinct_from(given)), and_(given.is_(None), changed))
        return stmt.on_conflict_do_update(
            index_elements=list(self.natural_key), set_=assignments, where=changed
        ).returning(inserted)

    def _values(self, obj: ModelT) -> dict[str, Any]:
        """The row's column values. A surrogate primary key always comes from the database; a natural one
        (part of ``natural_key``, such as a comuna's code) is sent like any other key column. ``None`` in a
        column with a server default is sent as ``DEFAULT``."""
        table = self._table()
        surrogate = {c.key for c in table.primary_key} - set(self.natural_key)
        values: dict[str, Any] = {}
        for c in table.columns:
            if c.key in surrogate:
                continue
            value = getattr(obj, c.key)
            values[c.key] = DEFAULT if value is None and c.server_default is not None else value
        return values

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
        pks = list(self._table().primary_key.columns)
        if len(pks) != 1:
            raise TypeError(f"{self.model.__name__} has a composite primary key: look rows up with get_by_key")
        return pks[0]

    def _order(self) -> list[Any]:
        return list(self._table().primary_key.columns)
