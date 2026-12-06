"""The import runner's provenance, written to the provenance tables (design §5.1).

``DbProvenance`` is the real ``ProvenanceRecorder``. For one run it writes:

* the source, ``data_source``, upserted from the adapter module's own row (slug, licence, publisher),
  so a licence or URL change reaches the database on the next run;
* the run, ``import_run``: ``running`` at the start; ``ok`` or ``failed``, with the error and the counts
  of the committed batches, at the end;
* each raw record, ``source_record``, redacted as the adapter gave it, with the hash of its payload; a
  record seen again keeps the run that first saw it and moves to this one;
* the rows each record produced and that landed, ``source_record_entity``, named by their natural key
  (a JSON array): the key the runner upserts them on, taken from the same repositories, so a link
  survives a database rebuild. Rows the adapter's ``derive`` hook built are linked through the
  ``derived`` (source_ref, row) pairs the runner passes.

``record`` runs inside the batch's transaction, so a failed batch leaves no provenance either.
"""

import hashlib
import json
from collections.abc import Mapping, Sequence
from typing import Any, override

from sqlalchemy import func, select, tuple_, update
from sqlalchemy.orm import Session
from sqlmodel import SQLModel, col

from hif_db import importing
from hif_db.importing import ImportReport, ProvenanceRecorder, Repositories
from hif_db.models import DataSource, ImportRun, SourceRecordEntity
from hif_db.models import SourceRecord as StoredRecord
from hif_db.repositories import (
    DataSourceRepository,
    ImportRunRepository,
    SourceRecordEntityRepository,
    SourceRecordRepository,
)

Derived = Sequence[tuple[str, SQLModel]]  # (source_ref of the record it came from, row)


def payload_sha256(payload: Mapping[str, Any], redacted_fields: Sequence[str] = ()) -> str:
    """The hash of what a ``source_record`` stores: the payload's canonical JSON and the redacted field
    names. Key order and spacing do not change it; a newly redacted field does."""
    stored = {"payload": payload, "redacted_fields": sorted(redacted_fields)}
    return hashlib.sha256(_canonical(stored).encode()).hexdigest()


def entity_key(values: Sequence[Any]) -> str:
    """A row's natural key as ``source_record_entity.entity_key``: a JSON array, so a null stays null and
    no value can collide with another key's (``["a|b","c"]`` is not ``["a","b|c"]``)."""
    return json.dumps(list(values), ensure_ascii=False, separators=(",", ":"), default=str)


def _canonical(value: Mapping[str, Any]) -> str:
    return json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(",", ":"), default=str)


class DbProvenance(ProvenanceRecorder):
    """``source`` is the adapter's own ``data_source`` row (its slug, licence and publisher); ``order`` the
    repositories the run upserts through, which name each table's natural key."""

    def __init__(
        self,
        source: DataSource,
        order: Repositories,
        *,
        params: Mapping[str, Any] | None = None,
        input_sha256: str | None = None,
    ) -> None:
        self.source = source
        self.params = dict(params or {})
        self.input_sha256 = input_sha256
        self._keys: dict[type[SQLModel], tuple[str, tuple[str, ...]]] = {}
        for repo in order:
            table = repo.model.__tablename__
            if not repo.natural_key or not isinstance(table, str):
                raise TypeError(f"{repo.__name__} has no natural key or table name to name its rows by")
            self._keys[repo.model] = (table, repo.natural_key)
        self._source_id: int | None = None

    @override
    def start_run(self, session: Session, slug: str, version: str) -> int:
        if slug != self.source.slug:
            raise ValueError(f"the adapter imports {slug!r}, but this recorder was given source {self.source.slug!r}")
        given = self.source.model_dump(exclude={"id", "created_at", "updated_at"})
        stored = DataSourceRepository(session).upsert(DataSource(**given))
        self._source_id = stored.id
        run = ImportRun(
            data_source_id=stored.id, adapter_version=version, params=self.params, input_sha256=self.input_sha256
        )
        return ImportRunRepository(session).add(run).id

    @override
    def record(
        self, session: Session, run_id: Any, records: Sequence[importing.SourceRecord], derived: Derived = ()
    ) -> None:
        """Store the batch's records and link each to the rows it produced that are in the database: a row
        the runner rejected (an unknown parent) gets no link. A record repeated in the batch is stored once,
        the last payload winning, and linked to the rows of every copy."""
        source_id = self._started()
        latest = {r.source_ref: r for r in records}
        SourceRecordRepository(session).upsert_many(
            StoredRecord(
                data_source_id=source_id,
                source_ref=ref,
                payload=json.loads(_canonical(r.payload)),
                redacted_fields=list(r.redacted_fields),
                payload_sha256=payload_sha256(r.payload, r.redacted_fields),
                first_run_id=run_id,
                last_run_id=run_id,
            )
            for ref, r in latest.items()
        )
        stored = session.execute(
            select(col(StoredRecord.source_ref), col(StoredRecord.id)).where(
                col(StoredRecord.data_source_id) == source_id, col(StoredRecord.source_ref).in_(latest)
            )
        )
        ids: dict[str, int] = dict(stored.all())
        produced = [(r.source_ref, row) for r in records for row in r.rows]
        produced += [(ref, row) for ref, row in derived if ref in ids]
        landed = self._landed(session, [row for _, row in produced])
        links: set[tuple[int, str, str]] = set()
        for ref, row in produced:
            table, names = self._naming(row)
            values = tuple(getattr(row, name) for name in names)
            if (table, values) in landed:
                links.add((ids[ref], table, entity_key(values)))
        SourceRecordEntityRepository(session).upsert_many(
            SourceRecordEntity(source_record_id=rid, entity_type=table, entity_key=key)
            for rid, table, key in sorted(links)
        )

    @override
    def finish_run(self, session: Session, run_id: Any, report: ImportReport, error: BaseException | None) -> None:
        inserted, updated, unchanged, rejected = report.totals()
        finished = session.execute(
            update(ImportRun)
            .where(col(ImportRun.id) == run_id)
            .values(
                status="failed" if error is not None else "ok",
                error=None if error is None else f"{type(error).__name__}: {error}",
                finished_at=func.now(),  # the database's clock, as for started_at
                inserted=inserted,
                updated=updated,
                unchanged=unchanged,
                rejected=rejected,
            )
        )
        if finished.rowcount != 1:  # type: ignore[attr-defined]  # an UPDATE's CursorResult has rowcount
            raise LookupError(f"import run {run_id} is gone")

    def _started(self) -> int:
        if self._source_id is None:
            raise RuntimeError("record() before start_run(): the runner starts a run first")
        return self._source_id

    def _naming(self, row: SQLModel) -> tuple[str, tuple[str, ...]]:
        naming = self._keys.get(type(row))
        if naming is None:
            raise TypeError(f"no repository in the run's order for {type(row).__name__}")
        return naming

    def _landed(self, session: Session, rows: Sequence[SQLModel]) -> set[tuple[str, tuple[Any, ...]]]:
        """The (table, natural key) pairs of ``rows`` that are in the database: one query per table."""
        wanted: dict[type[SQLModel], set[tuple[Any, ...]]] = {}
        for row in rows:
            _, names = self._naming(row)
            wanted.setdefault(type(row), set()).add(tuple(getattr(row, name) for name in names))
        found: set[tuple[str, tuple[Any, ...]]] = set()
        for model, keys in wanted.items():
            table, names = self._keys[model]
            columns = [getattr(model, name) for name in names]
            present = session.execute(select(*columns).where(tuple_(*columns).in_(keys)))
            found |= {(table, tuple(row)) for row in present}
        return found


__all__ = ["DbProvenance", "Derived", "entity_key", "payload_sha256"]
