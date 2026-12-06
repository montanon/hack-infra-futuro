"""The import runner: one loop for every source, so a new source is only an adapter.

An adapter yields ``SourceRecord``s: the record's id in its source, its payload (already redacted)
and the canonical rows it maps to, with ``content_sha256`` set: the hash of the row's canonical
values plus the adapter's version, with every reference to another row by that row's natural key
(an expediente's ``seia_id``, a comuna's ``cut``), never by a surrogate id. The hash is then stable
across databases, and a re-pointed reference is a change. Insert-only columns (an expediente's
``project_id``, which merges re-point) are not content and stay out of the hash.

The runner groups each batch's rows
by table and upserts them through the tables' repositories, parents first: it orders the tables it
is given by their foreign keys. Two optional hooks let an adapter reach rows written earlier in the
same batch:

- ``resolve`` fills foreign keys of the rows a record carries, by natural-key lookup, now that the
  parents are written; rows it drops count as rejected;
- ``derive`` builds a table's rows from the batch's records once their parents are written, for rows
  whose keys are the parents' generated ids (an expediente's project, its comunas). It returns the
  rows and how many it could not build (a parent the batch rejected, a name that matches nothing):
  those count as rejected. It runs in the batch's transaction, so a failed batch takes them back too.

Transactions:

- a real run commits batch by batch. If a batch fails, it rolls back, the batches before it stay,
  and the run stops with ``ImportRunError`` (carrying the counts of the committed batches);
- provenance (``ProvenanceRecorder``) is told about the run's start and end in their own short
  transactions, so a failure is recorded too, and about each batch inside that batch's transaction;
- a dry run does everything in one transaction and rolls it back: the counts are real, nothing is
  written, and provenance is not told.

Re-running an unchanged source is a no-op: every row counts as unchanged.

Rows that repeat a natural key within one batch are merged, the last one winning, and counted as
duplicates. A row whose parent comes only in a later batch is dropped by ``resolve`` (rejected): an
adapter keeps every parent a record's rows need in that record, or loads the parents first.
"""

import sys
from collections import defaultdict
from collections.abc import Callable, Iterable, Iterator, Mapping, Sequence
from dataclasses import dataclass, field
from itertools import batched
from typing import Any, Protocol, TextIO, override, runtime_checkable

from sqlalchemy.orm import Session
from sqlmodel import SQLModel

from hif_db.repository import BaseRepository
from hif_db.service import DatabaseService

DEFAULT_BATCH_SIZE = 1_000


@dataclass(frozen=True)
class SourceRecord:
    source_ref: str
    payload: Mapping[str, Any]
    rows: Sequence[SQLModel]
    redacted_fields: tuple[str, ...] = ()


class Adapter(Protocol):
    @property
    def data_source_slug(self) -> str: ...

    @property
    def version(self) -> str: ...

    def records(self) -> Iterable[SourceRecord]: ...


@dataclass(frozen=True)
class Derived:
    """Rows built by ``derive``. ``origins[i]`` is the ``source_ref`` of the record ``rows[i]`` came from,
    so provenance links derived rows as it links a record's own; give one per row, or none."""

    rows: Sequence[SQLModel]
    rejected: int = 0
    origins: Sequence[str] = ()

    def __post_init__(self) -> None:
        if self.origins and len(self.origins) != len(self.rows):
            raise ValueError(f"Derived has {len(self.rows)} rows but {len(self.origins)} origins")


@runtime_checkable
class Noter(Protocol):
    """The optional hook for what the counts do not show; its lines close the printed report."""

    def notes(self) -> list[str]: ...


@runtime_checkable
class Deriver(Protocol):
    """The optional hook for rows keyed by their parents' generated ids: build them after the parents
    are written. Called for every table, in dependency order; return ``Derived(())`` for the rest."""

    def derive(self, table: type[SQLModel], records: Sequence[SourceRecord], session: Session) -> Derived: ...


@runtime_checkable
class Resolver(Protocol):
    """The optional hook: return the rows to upsert, with their foreign keys filled."""

    def resolve(self, table: type[SQLModel], rows: list[SQLModel], session: Session) -> list[SQLModel]: ...


class ProvenanceRecorder(Protocol):
    """Writes the provenance tables. Each method gets a session inside an open transaction."""

    def start_run(self, session: Session, slug: str, version: str) -> Any: ...

    def record(
        self,
        session: Session,
        run_id: Any,
        records: Sequence[SourceRecord],
        *,
        derived: Sequence[tuple[str, SQLModel]] = (),
    ) -> None:
        """``derived``: (origin ``source_ref``, row) for each derived row written in the batch."""
        ...

    def finish_run(
        self, session: Session, run_id: Any, report: "ImportReport", error: BaseException | None
    ) -> None: ...


class NoProvenance(ProvenanceRecorder):
    """Records nothing: the default until the provenance tables exist."""

    @override
    def start_run(self, session: Session, slug: str, version: str) -> None:
        return None

    @override
    def record(
        self,
        session: Session,
        run_id: Any,
        records: Sequence[SourceRecord],
        *,
        derived: Sequence[tuple[str, SQLModel]] = (),
    ) -> None:
        return None

    @override
    def finish_run(self, session: Session, run_id: Any, report: "ImportReport", error: BaseException | None) -> None:
        return None


@dataclass(frozen=True)
class TableCounts:
    inserted: int = 0
    updated: int = 0
    unchanged: int = 0
    rejected: int = 0
    # Rows that repeated a natural key already seen in the same batch: merged, the last one wins.
    duplicates: int = 0

    def __add__(self, other: "TableCounts") -> "TableCounts":
        return TableCounts(
            self.inserted + other.inserted,
            self.updated + other.updated,
            self.unchanged + other.unchanged,
            self.rejected + other.rejected,
            self.duplicates + other.duplicates,
        )


@dataclass
class ImportReport:
    source: str
    dry_run: bool
    tables: dict[str, TableCounts] = field(default_factory=dict)
    # What the adapter wants a reader to see beyond the counts: the names it could not place, say.
    notes: list[str] = field(default_factory=list)

    def add(self, counts: Mapping[str, TableCounts]) -> None:
        for name, c in counts.items():
            self.tables[name] = self.tables.get(name, TableCounts()) + c

    def totals(self) -> tuple[int, int, int, int]:
        """Inserted, updated, unchanged and rejected rows over every table."""
        total = sum(self.tables.values(), TableCounts())
        return total.inserted, total.updated, total.unchanged, total.rejected

    def render(self) -> str:
        title = f"import {self.source}" + (" (dry run: nothing written)" if self.dry_run else "")
        width = max([len(name) for name in self.tables] + [len("table")])
        heads = ("inserted", "updated", "unchanged", "rejected", "duplicates")
        lines = [title, f"{'table':<{width}}  " + " ".join(f"{h:>10}" for h in heads)]
        for name, c in self.tables.items():
            values = (c.inserted, c.updated, c.unchanged, c.rejected, c.duplicates)
            lines.append(f"{name:<{width}}  " + " ".join(f"{v:>10}" for v in values))
        lines.extend(f"note: {note}" for note in self.notes)
        return "\n".join(lines) + "\n"


class ImportRunError(RuntimeError):
    """The run stopped. ``report`` holds the counts of the batches that were committed."""

    def __init__(self, message: str, report: ImportReport) -> None:
        super().__init__(message)
        self.report = report


NO_PROVENANCE = NoProvenance()
Repositories = Sequence[type[BaseRepository[Any]]]


def by_dependency(repos: Repositories) -> Repositories:
    """The repositories ordered so every table comes after the tables it references; otherwise in the
    order given. A table's reference to itself (a project folded into another) is not a dependency."""
    tables = {repo.model.__tablename__: repo for repo in repos}
    needs = {
        name: {fk.column.table.name for fk in repo.table().foreign_keys} & tables.keys() - {name}
        for name, repo in tables.items()
    }
    ordered: list[type[BaseRepository[Any]]] = []
    placed: set[str] = set()
    while len(ordered) < len(tables):
        ready = [name for name in tables if name not in placed and needs[name] <= placed]
        if not ready:
            stuck = sorted(set(tables) - placed)
            raise TypeError(f"the tables {stuck} reference each other in a cycle; load them in separate runs")
        for name in ready:
            ordered.append(tables[name])
            placed.add(name)
    return ordered


Batch = tuple[SourceRecord, ...]


def run_import(
    db: DatabaseService,
    adapter: Adapter,
    order: Repositories,
    *,
    batch_size: int = DEFAULT_BATCH_SIZE,
    dry_run: bool = False,
    provenance: ProvenanceRecorder = NO_PROVENANCE,
    out: TextIO = sys.stdout,
) -> ImportReport:
    """Load every record of ``adapter``, upserting rows table by table: the tables of ``order``,
    parents first by their foreign keys.

    The report is printed to ``out`` whether the run succeeds or stops.
    """
    if batch_size < 1:
        raise ValueError(f"batch_size must be at least 1, got {batch_size}")
    order = by_dependency(order)
    report = ImportReport(
        adapter.data_source_slug, dry_run, {repo.model.__tablename__: TableCounts() for repo in order}
    )
    try:
        if dry_run:
            _dry_run(db, adapter, order=order, batch_size=batch_size, report=report)
        else:
            run = _Run(db, adapter, order, batch_size, report, provenance)
            run.execute()
    finally:
        if isinstance(adapter, Noter):
            report.notes = adapter.notes()
        out.write(report.render())
    return report


def _drive(adapter: Adapter, batch_size: int, report: ImportReport, load: Callable[[Batch], None]) -> None:
    """Feed ``load`` one batch at a time. Any failure, including the adapter's own while it reads its
    source, stops the run as an ``ImportRunError`` naming the batch."""
    number = 0
    batches: Iterator[Batch] | None = None
    while True:
        number += 1
        try:
            if batches is None:
                batches = batched(adapter.records(), batch_size)
            batch = next(batches, None)
            if batch is None:
                return
            load(batch)
        except Exception as exc:
            raise ImportRunError(f"import {adapter.data_source_slug}: batch {number} failed: {exc}", report) from exc


def _dry_run(
    db: DatabaseService, adapter: Adapter, *, order: Repositories, batch_size: int, report: ImportReport
) -> None:
    with db.session() as session:
        try:
            _drive(
                adapter, batch_size, report, lambda batch: report.add(_load_batch(session, adapter, order, batch)[0])
            )
        finally:
            session.rollback()


@dataclass
class _Run:
    db: DatabaseService
    adapter: Adapter
    order: Repositories
    batch_size: int
    report: ImportReport
    provenance: ProvenanceRecorder
    run_id: Any = None

    def execute(self) -> None:
        with self.db.transaction() as session:
            self.run_id = self.provenance.start_run(session, self.adapter.data_source_slug, self.adapter.version)
        try:
            _drive(self.adapter, self.batch_size, self.report, self._load)
        except ImportRunError as stopped:
            try:
                self._finish(stopped.__cause__)
            except Exception as finish_error:  # noqa: BLE001  # the import's own error must win; this one goes in a note
                stopped.add_note(f"recording the failed run also failed: {finish_error!r}")
            raise
        try:
            self._finish(None)
        except Exception as exc:
            slug = self.adapter.data_source_slug
            raise ImportRunError(
                f"import {slug}: every batch loaded, but recording the run's finish failed: {exc}", self.report
            ) from exc

    def _load(self, batch: Batch) -> None:
        with self.db.transaction() as session:
            counts, derived = _load_batch(session, self.adapter, self.order, batch)
            self.provenance.record(session, self.run_id, batch, derived=derived)
        self.report.add(counts)  # only once the batch has committed

    def _finish(self, error: BaseException | None) -> None:
        with self.db.transaction() as session:
            self.provenance.finish_run(session, self.run_id, self.report, error)


def _load_batch(
    session: Session, adapter: Adapter, order: Repositories, batch: Sequence[SourceRecord]
) -> tuple[dict[str, TableCounts], list[tuple[str, SQLModel]]]:
    """The batch's counts per table, and (origin, row) for every derived row that carries its origin."""
    by_model: dict[type[SQLModel], list[SQLModel]] = defaultdict(list)
    known = {repo.model for repo in order}
    for rec in batch:
        for row in rec.rows:
            if type(row) not in known:
                raise TypeError(f"record {rec.source_ref!r} has a {type(row).__name__} row, and no repository for it")
            by_model[type(row)].append(row)
    counts: dict[str, TableCounts] = {}
    origins: list[tuple[str, SQLModel]] = []
    for repo in order:
        rows = by_model.get(repo.model, [])
        unique = _last_per_key(repo, rows)
        kept = adapter.resolve(repo.model, unique, session) if isinstance(adapter, Resolver) and unique else unique
        derived = adapter.derive(repo.model, batch, session) if isinstance(adapter, Deriver) else Derived(())
        origins.extend(zip(derived.origins, derived.rows, strict=True) if derived.origins else ())
        given = [*kept, *derived.rows]
        resolved = _last_per_key(repo, given)  # resolving can make two rows' keys equal
        if not resolved and not derived.rejected:
            continue
        result = repo(session).upsert_many(resolved)
        counts[repo.model.__tablename__] = TableCounts(
            result.inserted,
            result.updated,
            result.unchanged,
            rejected=len(unique) - len(kept) + derived.rejected,
            duplicates=(len(rows) - len(unique)) + (len(given) - len(resolved)),
        )
    return counts, origins


def _last_per_key(repo: type[BaseRepository[Any]], rows: list[SQLModel]) -> list[SQLModel]:
    """One row per natural key, the last one given; in first-seen order. Two records often carry the
    same shared row (the comuna both expedientes sit in), and a statement cannot write a key twice."""
    if not repo.natural_key:
        return rows
    by_key: dict[tuple[Any, ...], SQLModel] = {}
    for row in rows:
        by_key[tuple(getattr(row, name) for name in repo.natural_key)] = row
    return list(by_key.values())
