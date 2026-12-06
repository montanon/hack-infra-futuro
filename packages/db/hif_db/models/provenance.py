"""Provenance (design §5.1): where every imported row came from, which run wrote it, and its raw record.

``data_source`` → ``import_run`` → ``source_record`` → ``source_record_entity``. A new source is a
``data_source`` row and an adapter, not a migration (ADR-0020). Payloads are stored **after** the
adapter redacts fields that can name a natural person; the dropped field names are kept.
"""

from datetime import datetime
from typing import Any

from sqlalchemy import CheckConstraint, DateTime, Index, Text, UniqueConstraint, func
from sqlalchemy.dialects.postgresql import ARRAY, JSONB
from sqlalchemy.ext.mutable import MutableDict
from sqlmodel import Field

from hif_db.models._base import Timestamped, fk_field, hex_sha256, id_field, jsonb_field, one_of

SOURCE_KINDS = ("file", "api", "scrape", "manual", "gold")
RUN_STATUSES = ("running", "ok", "failed")


class DataSource(Timestamped, table=True):
    __tablename__ = "data_source"
    __table_args__ = (UniqueConstraint("slug"), one_of("kind", SOURCE_KINDS, "kind"))

    id: int = id_field()  # set by the database at flush; never read before
    slug: str = Field(max_length=100)
    title: str
    kind: str = Field(max_length=20)
    publisher: str | None = None
    url: str | None = None
    licence: str | None = None
    personal_data_note: str | None = None


class ImportRun(Timestamped, table=True):
    __tablename__ = "import_run"
    __table_args__ = (
        one_of("status", RUN_STATUSES, "status"),
        CheckConstraint("inserted >= 0 AND updated >= 0 AND unchanged >= 0 AND rejected >= 0", name="counts"),
        Index(None, "data_source_id", "started_at"),
    )

    id: int = id_field()  # set by the database at flush; never read before
    data_source_id: int = fk_field("data_source.id")
    adapter_version: str = Field(max_length=40)
    status: str = Field(default="running", max_length=10)
    started_at: datetime = Field(  # server default
        default=None,
        sa_type=DateTime(timezone=True),
        sa_column_kwargs={"server_default": func.now(), "nullable": False},
    )
    finished_at: datetime | None = Field(default=None, sa_type=DateTime(timezone=True))
    params: dict[str, Any] = jsonb_field()
    input_sha256: str | None = Field(default=None, max_length=64)
    inserted: int = 0
    updated: int = 0
    unchanged: int = 0
    rejected: int = 0
    error: str | None = None


class SourceRecord(Timestamped, table=True):
    """One record as a source gave it (redacted), keyed by the source's own id for it."""

    __tablename__ = "source_record"
    __table_args__ = (UniqueConstraint("data_source_id", "source_ref"), hex_sha256("payload_sha256"))

    id: int = id_field()  # set by the database at flush; never read before
    data_source_id: int = fk_field("data_source.id")
    source_ref: str
    payload: dict[str, Any] = Field(
        default_factory=dict, sa_type=MutableDict.as_mutable(JSONB), sa_column_kwargs={"nullable": False}
    )
    redacted_fields: list[str] = Field(
        default_factory=list, sa_type=ARRAY(Text), sa_column_kwargs={"server_default": "{}", "nullable": False}
    )
    payload_sha256: str = Field(max_length=64)
    first_run_id: int = fk_field("import_run.id")
    last_run_id: int = fk_field("import_run.id")
    gone_at: datetime | None = Field(default=None, sa_type=DateTime(timezone=True))


class SourceRecordEntity(Timestamped, table=True):
    """A row a source record produced; ``entity_key`` is text so it can name ``comuna.cut`` as well as an id."""

    __tablename__ = "source_record_entity"
    __table_args__ = (
        UniqueConstraint("source_record_id", "entity_type", "entity_key"),
        Index(None, "entity_type", "entity_key"),
    )

    id: int = id_field()  # set by the database at flush; never read before
    source_record_id: int = fk_field("source_record.id")
    entity_type: str = Field(max_length=63)
    entity_key: str = Field(sa_type=Text)


__all__ = ["DataSource", "ImportRun", "SourceRecord", "SourceRecordEntity"]
