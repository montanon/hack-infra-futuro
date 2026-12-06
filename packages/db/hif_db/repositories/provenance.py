"""Repositories for the provenance layer (design §5.1): sources, runs, raw records and what they produced."""

from collections import defaultdict
from collections.abc import Iterable
from typing import ClassVar

from sqlalchemy import ARRAY, BigInteger, Text, func, literal, or_, update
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
    """A record keeps the run that first saw it. Being seen again is bookkeeping, not a change: the
    record follows the run (``last_run_id``) and stops being gone (``gone_at``), without counting as
    updated or moving ``updated_at`` when its payload is the same."""

    model = SourceRecord
    natural_key: ClassVar[tuple[str, ...]] = ("data_source_id", "source_ref")
    insert_only: ClassVar[frozenset[str]] = frozenset({"id", "created_at", "first_run_id"})
    hash_column: ClassVar[str] = "payload_sha256"

    def upsert_many(self, objs: Iterable[SourceRecord]) -> UpsertResult:
        records = list(objs)
        result = super().upsert_many(records)
        self._move_last_run(records)
        return result

    def _move_last_run(self, records: list[SourceRecord]) -> None:
        """Mark every given record as seen by its run, including those the upsert skipped as unchanged.

        The keys travel as two arrays joined with ``unnest``: one statement and two parameters for any
        number of records, where an ``IN`` list of key pairs hits Postgres's parameter and stack limits.
        """
        by_run: dict[int, list[SourceRecord]] = defaultdict(list)
        for r in records:
            if r.gone_at is None:  # a record passed with gone_at is being marked gone, not seen
                by_run[r.last_run_id].append(r)
        last_run, gone_at = col(SourceRecord.last_run_id), col(SourceRecord.gone_at)
        for run_id, seen in by_run.items():
            keys = (
                func.unnest(
                    literal([r.data_source_id for r in seen], ARRAY(BigInteger)),
                    literal([r.source_ref for r in seen], ARRAY(Text)),
                )
                .table_valued("data_source_id", "source_ref")
                .render_derived(name="seen")
            )
            stmt = (
                update(SourceRecord)
                .where(
                    col(SourceRecord.data_source_id) == keys.c.data_source_id,
                    col(SourceRecord.source_ref) == keys.c.source_ref,
                    or_(last_run.is_distinct_from(run_id), gone_at.is_not(None)),
                )
                # Naming updated_at keeps its value: the column's onupdate would move it.
                .values({last_run: run_id, gone_at: None, col(SourceRecord.updated_at): col(SourceRecord.updated_at)})
                .execution_options(synchronize_session=False)
            )
            self.session.execute(stmt)
        self.session.expire_all()


class SourceRecordEntityRepository(BaseRepository[SourceRecordEntity]):
    model = SourceRecordEntity
    natural_key: ClassVar[tuple[str, ...]] = ("source_record_id", "entity_type", "entity_key")
