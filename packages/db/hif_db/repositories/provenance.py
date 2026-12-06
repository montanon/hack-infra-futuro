"""Repositories for the provenance layer (design §5.1): sources, runs, raw records and what they produced."""

from collections import defaultdict
from collections.abc import Iterable
from typing import Any, ClassVar

from sqlalchemy import tuple_, update
from sqlmodel import col

from hif_db.models import DataSource, ImportRun, SourceRecord, SourceRecordEntity
from hif_db.repository import BaseRepository, UpsertResult


class DataSourceRepository(BaseRepository[DataSource]):
    model = DataSource
    natural_key: ClassVar[tuple[str, ...]] = ("slug",)


class ImportRunRepository(BaseRepository[ImportRun]):
    """Runs are appended (``add``), never upserted: there is no natural key."""

    model = ImportRun


class SourceRecordRepository(BaseRepository[SourceRecord]):
    """A record keeps the run that first saw it; ``last_run_id`` follows every run that sees it again,
    without counting the record as updated when its payload did not change."""

    model = SourceRecord
    natural_key: ClassVar[tuple[str, ...]] = ("data_source_id", "source_ref")
    insert_only: ClassVar[frozenset[str]] = frozenset({"id", "created_at", "first_run_id"})
    hash_column: ClassVar[str | None] = "payload_sha256"

    def upsert_many(self, objs: Iterable[SourceRecord]) -> UpsertResult:
        records = list(objs)
        result = super().upsert_many(records)
        self._move_last_run(records)
        return result

    def _move_last_run(self, records: list[SourceRecord]) -> None:
        """Point every given record at its run, including those the upsert skipped as unchanged. This is
        bookkeeping, not content: it is not counted, and ``updated_at`` stays."""
        by_run: dict[int, list[tuple[Any, ...]]] = defaultdict(list)
        for r in records:
            by_run[r.last_run_id].append((r.data_source_id, r.source_ref))
        key = tuple_(col(SourceRecord.data_source_id), col(SourceRecord.source_ref))
        last_run, updated_at = col(SourceRecord.last_run_id), col(SourceRecord.updated_at)
        for run_id, keys in by_run.items():
            stmt = (
                update(SourceRecord)
                .where(key.in_(keys), last_run.is_distinct_from(run_id))
                .values({last_run: run_id, updated_at: updated_at})
                .execution_options(synchronize_session=False)
            )
            self.session.execute(stmt)
        self.session.expire_all()


class SourceRecordEntityRepository(BaseRepository[SourceRecordEntity]):
    model = SourceRecordEntity
    natural_key: ClassVar[tuple[str, ...]] = ("source_record_id", "entity_type", "entity_key")
