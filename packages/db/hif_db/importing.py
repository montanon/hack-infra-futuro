"""The import runner: one loop for every source, so a new source is only an adapter.

An adapter yields ``SourceRecord``s: the record's id in its source, its payload (already redacted)
and the canonical rows it maps to, with ``content_sha256`` set. The runner groups each batch's rows
by table and upserts them through the tables' repositories, in the order the caller gives (parents
first). Before each table it calls the adapter's optional ``resolve`` hook, which fills foreign keys
by natural-key lookup now that the parents are written; rows the hook drops count as rejected.

Transactions:

- a real run commits batch by batch. If a batch fails, it rolls back, the batches before it stay,
  and the run stops with ``ImportRunError`` (carrying the counts of the committed batches);
- provenance (``ProvenanceRecorder``) is told about the run's start and end in their own short
  transactions, so a failure is recorded too, and about each batch inside that batch's transaction;
- a dry run does everything in one transaction and rolls it back: the counts are real, nothing is
  written, and provenance is not told.

Re-running an unchanged source is a no-op: every row counts as unchanged.
"""

import sys
from collections import defaultdict
from collections.abc import Iterable, Iterator, Mapping, Sequence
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
    data_source_slug: str
    version: str

    def records(self) -> Iterable[SourceRecord]: ...


@runtime_checkable
class Resolver(Protocol):
    """The optional hook: return the rows to upsert, with their foreign keys filled."""

    def resolve(self, table: type[SQLModel], rows: list[SQLModel], session: Session) -> list[SQLModel]: ...


class ProvenanceRecorder(Protocol):
    """Writes the provenance tables. Each method gets a session inside an open transaction."""

    def start_run(self, session: Session, slug: str, version: str) -> Any: ...

    def record(self, session: Session, run_id: Any, records: Sequence[SourceRecord]) -> None: ...

    def finish_run(
        self, session: Session, run_id: Any, report: "ImportReport", error: BaseException | None
    ) -> None: ...


class NoProvenance(ProvenanceRecorder):
    """Records nothing: the default until the provenance tables exist."""

    @override
    def start_run(self, session: Session, slug: str, version: str) -> None:
        return None

    @override
    def record(self, session: Session, run_id: Any, records: Sequence[SourceRecord]) -> None:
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

    def __add__(self, other: "TableCounts") -> "TableCounts":
        return TableCounts(
            self.inserted + other.inserted,
            self.updated + other.updated,
            self.unchanged + other.unchanged,
            self.rejected + other.rejected,
        )


@dataclass
class ImportReport:
    source: str
    dry_run: bool
    tables: dict[str, TableCounts] = field(default_factory=dict)

    def add(self, counts: Mapping[str, TableCounts]) -> None:
        for name, c in counts.items():
            self.tables[name] = self.tables.get(name, TableCounts()) + c

    def totals(self) -> tuple[int, int, int, int]:
        total = sum(self.tables.values(), TableCounts())
        return total.inserted, total.updated, total.unchanged, total.rejected

    def render(self) -> str:
        title = f"import {self.source}" + (" (dry run: nothing written)" if self.dry_run else "")
        width = max([len(name) for name in self.tables] + [len("table")])
        lines = [title, f"{'table':<{width}}  {'inserted':>9} {'updated':>9} {'unchanged':>9} {'rejected':>9}"]
        for name, c in self.tables.items():
            lines.append(f"{name:<{width}}  {c.inserted:>9} {c.updated:>9} {c.unchanged:>9} {c.rejected:>9}")
        return "\n".join(lines) + "\n"


class ImportRunError(RuntimeError):
    """The run stopped. ``report`` holds the counts of the batches that were committed."""

    def __init__(self, message: str, report: ImportReport) -> None:
        super().__init__(message)
        self.report = report


Repositories = Sequence[type[BaseRepository[Any]]]


def run_import(
    db: DatabaseService,
    adapter: Adapter,
    order: Repositories,
    *,
    batch_size: int = DEFAULT_BATCH_SIZE,
    dry_run: bool = False,
    provenance: ProvenanceRecorder | None = None,
    out: TextIO = sys.stdout,
) -> ImportReport:
    """Load every record of ``adapter``, upserting rows table by table in ``order`` (parents first)."""
    if batch_size < 1:
        raise ValueError(f"batch_size must be at least 1, got {batch_size}")
    report = ImportReport(
        adapter.data_source_slug, dry_run, {repo.model.__tablename__: TableCounts() for repo in order}
    )
    batches = enumerate(batched(adapter.records(), batch_size), start=1)
    if dry_run:
        _dry_run(db, adapter, order=order, batches=batches, report=report)
    else:
        _real_run(db, adapter, order=order, batches=batches, report=report, provenance=provenance or NoProvenance())
    out.write(report.render())
    return report


def _dry_run(
    db: DatabaseService,
    adapter: Adapter,
    *,
    order: Repositories,
    batches: Iterator[tuple[int, tuple[SourceRecord, ...]]],
    report: ImportReport,
) -> None:
    with db.session() as session:
        try:
            for number, batch in batches:
                try:
                    report.add(_load_batch(session, adapter, order, batch))
                except Exception as exc:
                    raise _failed(adapter, number, exc, report) from exc
        finally:
            session.rollback()


def _real_run(
    db: DatabaseService,
    adapter: Adapter,
    *,
    order: Repositories,
    batches: Iterator[tuple[int, tuple[SourceRecord, ...]]],
    report: ImportReport,
    provenance: ProvenanceRecorder,
) -> None:
    with db.transaction() as session:
        run_id = provenance.start_run(session, adapter.data_source_slug, adapter.version)
    try:
        for number, batch in batches:
            try:
                with db.transaction() as session:
                    counts = _load_batch(session, adapter, order, batch)
                    provenance.record(session, run_id, batch)
            except Exception as exc:
                raise _failed(adapter, number, exc, report) from exc
            report.add(counts)  # only once the batch has committed
    except ImportRunError as stopped:
        with db.transaction() as session:
            provenance.finish_run(session, run_id, report, stopped.__cause__)
        raise
    with db.transaction() as session:
        provenance.finish_run(session, run_id, report, None)


def _load_batch(
    session: Session, adapter: Adapter, order: Repositories, batch: Sequence[SourceRecord]
) -> dict[str, TableCounts]:
    by_model: dict[type[SQLModel], list[SQLModel]] = defaultdict(list)
    known = {repo.model for repo in order}
    for rec in batch:
        for row in rec.rows:
            if type(row) not in known:
                raise TypeError(f"record {rec.source_ref!r} has a {type(row).__name__} row, and no repository for it")
            by_model[type(row)].append(row)
    counts: dict[str, TableCounts] = {}
    for repo in order:
        rows = by_model.get(repo.model, [])
        if not rows:
            continue
        kept = adapter.resolve(repo.model, rows, session) if isinstance(adapter, Resolver) else rows
        result = repo(session).upsert_many(kept)
        counts[repo.model.__tablename__] = TableCounts(
            result.inserted, result.updated, result.unchanged, rejected=len(rows) - len(kept)
        )
    return counts


def _failed(adapter: Adapter, number: int, exc: Exception, report: ImportReport) -> ImportRunError:
    return ImportRunError(f"import {adapter.data_source_slug}: batch {number} failed: {exc}", report)
