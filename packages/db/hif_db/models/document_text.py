"""Parsed document text (HIF-104, design 5.6b): one parse run per blob and parsing engine, its pages, and the
chunks full-text search finds.

A run belongs to a blob, so bytes shared by several files are parsed once. The engine (docparse's engine
object) and the config are identified by hashes, so a new engine or config queues a new run and old runs stay.
Pages and chunks are written only in the run's final transaction, and a finished run never changes.
``attempts`` is the fencing token: only the worker that holds the current value may renew the lease, release
or finish the run. Citations use ``(parse_run_id, chunk_no)``, never ``text_chunk.id``.
"""

from datetime import datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    Computed,
    DateTime,
    Index,
    Integer,
    Numeric,
    SmallInteger,
    Text,
    UniqueConstraint,
    column,
)
from sqlalchemy.dialects.postgresql import ARRAY, JSONB, TSVECTOR
from sqlmodel import Field

from hif_db.models._base import Timestamped, hex_sha256, id_field, jsonb_field, one_of

PARSE_STATUSES = ("queued", "running", "ok", "partial", "failed", "unsupported", "too_large", "encrypted")
PAGE_METHODS = ("text", "ocr")
MAX_ATTEMPTS = 3
SEARCH_CONFIG = "spanish"
TSV_EXPRESSION = f"to_tsvector('{SEARCH_CONFIG}'::regconfig, text)"


def _nullable_timestamptz() -> Any:
    return Field(default=None, sa_type=DateTime(timezone=True), nullable=True)


class ParseRun(Timestamped, table=True):
    """One parsing engine's reading of one blob under one config."""

    __tablename__ = "parse_run"
    __table_args__ = (
        UniqueConstraint("blob_id", "engine_sha256", "config_sha256"),
        UniqueConstraint("id", "blob_id"),  # target of composite foreign keys
        hex_sha256("engine_sha256"),
        hex_sha256("config_sha256"),
        CheckConstraint("schema_version > 0", name="schema_version_positive"),
        CheckConstraint(f"attempts BETWEEN 0 AND {MAX_ATTEMPTS}", name="attempts_range"),
        CheckConstraint("(status IN ('ok', 'partial')) OR NOT is_current", name="current_only_if_readable"),
        one_of("status", PARSE_STATUSES, "status"),
        Index("uq_parse_run_current_blob", "blob_id", unique=True, postgresql_where=column("is_current").is_(True)),
        Index(None, "status", "lease_expires_at"),
    )

    id: int = id_field()  # set by the database at flush; never read before
    blob_id: int = Field(foreign_key="blob.id", ondelete="RESTRICT", sa_type=BigInteger)  # the NK leads with it
    engine: dict[str, Any] = jsonb_field()  # docparse's engine object: docling, torch, tesseract, models_sha256, ...
    engine_sha256: str = Field(max_length=64)  # sha256 of the canonical engine JSON
    config_sha256: str = Field(max_length=64)
    schema_version: int = Field(sa_type=SmallInteger)  # docparse's response schema
    status: str = Field(default="queued", max_length=12, sa_column_kwargs={"server_default": "queued"})
    attempts: int = Field(default=0, sa_type=SmallInteger, sa_column_kwargs={"server_default": "0"})
    lease_expires_at: datetime | None = _nullable_timestamptz()
    started_at: datetime | None = _nullable_timestamptz()
    finished_at: datetime | None = _nullable_timestamptz()
    paginated: bool | None = Field(default=None, sa_type=Boolean, nullable=True)  # null until finished
    truncated: bool | None = Field(default=None, sa_type=Boolean, nullable=True)
    page_count: int | None = Field(default=None, sa_type=Integer, nullable=True)  # the file's, may exceed stored pages
    duration_ms: int | None = Field(default=None, sa_type=Integer, nullable=True)
    char_count: int | None = Field(default=None, sa_type=BigInteger, nullable=True)
    errors: list[str] = Field(  # component names of a partial parse
        default_factory=list, sa_type=ARRAY(Text), sa_column_kwargs={"server_default": "{}", "nullable": False}
    )
    error: str | None = Field(default=None, sa_type=Text, nullable=True)  # exception class and exit code, never text
    is_current: bool = Field(default=False, sa_type=Boolean, sa_column_kwargs={"server_default": "false"})
    # An archive's unpack (HIF-173): docparse's manifest, every member listed, skipped ones included.
    manifest: dict[str, Any] | None = Field(default=None, sa_type=JSONB, nullable=True)


class ParsedPage(Timestamped, table=True):
    """One page of a finished run's text."""

    __tablename__ = "parsed_page"
    __table_args__ = (
        CheckConstraint("page_no >= 1", name="page_no_positive"),
        CheckConstraint("char_count >= 0", name="char_count_non_negative"),
        CheckConstraint("ocr_confidence IS NULL OR (ocr_confidence BETWEEN 0 AND 1)", name="ocr_confidence_range"),
        CheckConstraint("method = 'ocr' OR ocr_confidence IS NULL", name="ocr_confidence_only_for_ocr"),
        one_of("method", PAGE_METHODS, "method"),
    )

    parse_run_id: int = Field(primary_key=True, foreign_key="parse_run.id", ondelete="CASCADE", sa_type=BigInteger)
    page_no: int = Field(primary_key=True, sa_type=Integer)
    method: str = Field(default="text", max_length=8, sa_column_kwargs={"server_default": "text"})
    text: str = Field(sa_type=Text)
    markdown: str = Field(sa_type=Text)  # docparse's per-page markdown, used for headings
    char_count: int = Field(sa_type=Integer)
    ocr_confidence: Decimal | None = Field(default=None, sa_type=Numeric(4, 3), nullable=True)  # mean, 0..1


class TextChunk(Timestamped, table=True):
    """A searchable span of text, inside one run and so one blob."""

    __tablename__ = "text_chunk"
    __table_args__ = (
        UniqueConstraint("parse_run_id", "chunk_no"),
        CheckConstraint("chunk_no >= 0", name="chunk_no_non_negative"),
        CheckConstraint("1 <= page_from AND page_from <= page_to", name="page_range"),
        CheckConstraint("char_count >= 0", name="char_count_non_negative"),
        Index(None, "tsv", postgresql_using="gin"),
    )

    id: int = id_field()  # set by the database at flush; never read before
    parse_run_id: int = Field(foreign_key="parse_run.id", ondelete="CASCADE", sa_type=BigInteger)  # the NK leads
    chunk_no: int = Field(sa_type=Integer)
    page_from: int = Field(sa_type=Integer)
    page_to: int = Field(sa_type=Integer)
    heading_path: list[str] = Field(
        default_factory=list, sa_type=ARRAY(Text), sa_column_kwargs={"server_default": "{}", "nullable": False}
    )
    text: str = Field(sa_type=Text)
    char_count: int = Field(sa_type=Integer)
    has_ocr: bool = Field(default=False, sa_type=Boolean, sa_column_kwargs={"server_default": "false"})
    # Generated by the database; autogenerate ignores the expression, so a test reads it back.
    tsv: str | None = Field(
        default=None,
        sa_type=TSVECTOR,
        sa_column_kwargs={"nullable": True},
        sa_column_args=[Computed(TSV_EXPRESSION, persisted=True)],
    )
