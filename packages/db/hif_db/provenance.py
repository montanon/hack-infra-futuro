"""The import runner's provenance, written to the provenance tables (design §5.1).

``DbProvenance`` is the real ``ProvenanceRecorder``. For one run it writes:

* the source, ``data_source``, upserted from the attribution the adapter's owner gives (``SourceInfo``),
  so a licence or URL change reaches the row on the next run;
* the run, ``import_run``: ``running`` at the start; ``ok`` or ``failed``, with the error and the counts
  of the committed batches, at the end;
* each raw record, ``source_record``, redacted as the adapter gave it, with the hash of its payload; a
  record seen again keeps the run that first saw it and moves to this one;
* the rows each record produced, ``source_record_entity``, named by their natural key: the same key
  the runner upserts them on, taken from the same repositories, so a link survives a database rebuild.

``record`` runs inside the batch's transaction, so a failed batch leaves no provenance either.
"""

import hashlib
import json
from collections.abc import Mapping, Sequence
from dataclasses import asdict, dataclass
from typing import Any, override

from sqlalchemy import func, select, update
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

KEY_SEPARATOR = "|"


@dataclass(frozen=True)
class SourceInfo:
    """A source's attribution: what ``data_source`` says about where the data comes from."""

    title: str
    kind: str  # file, api, scrape, manual or gold
    publisher: str | None = None
    url: str | None = None
    licence: str | None = None
    personal_data_note: str | None = None


def payload_sha256(payload: Mapping[str, Any]) -> str:
    """The hash of a payload's canonical JSON: key order and spacing do not change it."""
    return hashlib.sha256(_canonical(payload).encode()).hexdigest()


def _canonical(payload: Mapping[str, Any]) -> str:
    return json.dumps(payload, sort_keys=True, ensure_ascii=False, separators=(",", ":"), default=str)


class DbProvenance(ProvenanceRecorder):
    def __init__(
        self,
        info: SourceInfo,
        order: Repositories,
        *,
        params: Mapping[str, Any] | None = None,
        input_sha256: str | None = None,
    ) -> None:
        self.info = info
        self.params = dict(params or {})
        self.input_sha256 = input_sha256
        self._names: dict[type[SQLModel], _RowNaming] = {}
        for repo in order:
            table = repo.model.__tablename__
            if not repo.natural_key or not isinstance(table, str):
                raise TypeError(f"{repo.__name__} has no natural key or table name to name its rows by")
            self._names[repo.model] = _RowNaming(table, repo.natural_key)
        self._source_id: int | None = None

    @override
    def start_run(self, session: Session, slug: str, version: str) -> int:
        source = DataSourceRepository(session).upsert(DataSource(slug=slug, **asdict(self.info)))
        self._source_id = source.id
        run = ImportRun(
            data_source_id=source.id, adapter_version=version, params=self.params, input_sha256=self.input_sha256
        )
        return ImportRunRepository(session).add(run).id

    @override
    def record(self, session: Session, run_id: Any, records: Sequence[importing.SourceRecord]) -> None:
        source_id = self._started()
        latest = {r.source_ref: r for r in records}  # a record repeated in a batch: the last one wins
        SourceRecordRepository(session).upsert_many(
            StoredRecord(
                data_source_id=source_id,
                source_ref=ref,
                payload=json.loads(_canonical(r.payload)),
                redacted_fields=list(r.redacted_fields),
                payload_sha256=payload_sha256(r.payload),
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
        links = {(ids[ref], *self._naming(row).name(row)) for ref, r in latest.items() for row in r.rows}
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

    def _naming(self, row: SQLModel) -> "_RowNaming":
        naming = self._names.get(type(row))
        if naming is None:
            raise TypeError(f"no repository in the run's order for {type(row).__name__}")
        return naming


@dataclass(frozen=True)
class _RowNaming:
    """How a ``source_record_entity`` names a row: its table and its natural key's values."""

    table: str
    key: tuple[str, ...]

    def name(self, row: SQLModel) -> tuple[str, str]:
        return self.table, KEY_SEPARATOR.join(str(getattr(row, column)) for column in self.key)


__all__ = ["DbProvenance", "SourceInfo", "payload_sha256"]
