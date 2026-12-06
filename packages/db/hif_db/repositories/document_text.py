"""Parse runs, their pages and chunks, and text search (HIF-104, design 5.6b: Q9, Q10, Q11).

``ParseRunRepository`` is the work queue and the fenced writer. A worker claims a run (``attempts`` goes up and
is the fencing token), may renew the lease, and ends with ``finish`` or ``fail``. Every one of those compares
``attempts`` and ``status = 'running'``: a worker whose lease expired and whose run was claimed again gets
``False`` and writes nothing. A finished run never changes, because a finished status is never ``running``.
Repositories never commit; the caller's ``DatabaseService.transaction()`` block does.
"""

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import timedelta
from decimal import Decimal
from typing import Any, ClassVar

from sqlalchemy import Row, Select, Table, and_, exists, func, literal_column, or_, select, true, update
from sqlalchemy.dialects.postgresql import aggregate_order_by, insert
from sqlalchemy.orm import Session
from sqlalchemy.sql.elements import ColumnClause
from sqlmodel import SQLModel

from hif_db.models import Document, DocumentFile, ParsedPage, ParseRun, TextChunk
from hif_db.models.document_text import MAX_ATTEMPTS, SEARCH_CONFIG
from hif_db.repository import BaseRepository

FINISHED_OK = ("ok", "partial")
REJECTED = ("failed", "unsupported", "too_large", "encrypted")
_CONFIG: ColumnClause[Any] = literal_column(f"'{SEARCH_CONFIG}'::regconfig")


def _table(model: type[SQLModel]) -> Table:
    table = getattr(model, "__table__", None)
    if not isinstance(table, Table):  # pragma: no cover - SQLModel table models always have one
        raise TypeError(f"{model.__name__} is not a table model")
    return table


@dataclass(frozen=True)
class PageRow:
    page_no: int
    method: str
    text: str
    markdown: str
    ocr_confidence: Decimal | None = None  # mean OCR confidence, 0..1; None unless the page was OCR


@dataclass(frozen=True)
class ChunkRow:
    chunk_no: int
    page_from: int
    page_to: int
    heading_path: Sequence[str]
    text: str
    has_ocr: bool


class ParseRunRepository(BaseRepository[ParseRun]):
    model = ParseRun
    natural_key: ClassVar[tuple[str, ...]] = ("blob_id", "engine_sha256", "config_sha256")

    def queue(
        self,
        blob_ids: Sequence[int],
        *,
        engine: dict[str, Any],
        engine_sha256: str,
        config_sha256: str,
        schema_version: int,
    ) -> int:
        """Queue one run per blob that has none for this engine and config; return how many were inserted."""
        wanted = sorted(set(blob_ids))
        if not wanted:
            return 0
        rows = [
            {
                "blob_id": blob_id,
                "engine": engine,
                "engine_sha256": engine_sha256,
                "config_sha256": config_sha256,
                "schema_version": schema_version,
            }
            for blob_id in wanted
        ]
        t = self.table()
        stmt = insert(t).values(rows).on_conflict_do_nothing(index_elements=list(self.natural_key)).returning(t.c.id)
        return len(self.session.execute(stmt).all())

    def claim_next(self, lease: timedelta) -> tuple[int, int] | None:
        """Claim the oldest queued run, or one whose lease expired: ``(run_id, attempts)``, or None when none.

        A run whose lease expired with every attempt spent (an OOM kill, say) becomes ``failed`` first.
        """
        t = self.table()
        self.session.execute(
            update(t)
            .where(t.c.status == "running", t.c.lease_expires_at < func.now(), t.c.attempts >= MAX_ATTEMPTS)
            .values(status="failed", finished_at=func.now(), lease_expires_at=None, error="lease_expired")
        )
        next_id = (
            select(t.c.id)
            .where(
                or_(t.c.status == "queued", and_(t.c.status == "running", t.c.lease_expires_at < func.now())),
                t.c.attempts < MAX_ATTEMPTS,
            )
            .order_by(t.c.id)
            .limit(1)
            .with_for_update(skip_locked=True)
            .scalar_subquery()
        )
        row = self.session.execute(
            update(t)
            .where(t.c.id == next_id)
            .values(
                status="running",
                attempts=t.c.attempts + 1,
                lease_expires_at=func.now() + lease,
                started_at=func.coalesce(t.c.started_at, func.now()),
            )
            .returning(t.c.id, t.c.attempts)
        ).first()
        return None if row is None else (row[0], row[1])

    def renew(self, run_id: int, attempts: int, lease: timedelta) -> bool:
        """Extend the lease; False when this worker was fenced out."""
        t = self.table()
        result = self.session.execute(
            update(t).where(self._mine(run_id, attempts)).values(lease_expires_at=func.now() + lease).returning(t.c.id)
        )
        return result.first() is not None

    def release(self, run_id: int, attempts: int) -> bool:
        """Give the run back (the service was busy): queued again, and the attempt is not spent. Fenced."""
        t = self.table()
        result = self.session.execute(
            update(t)
            .where(self._mine(run_id, attempts))
            .values(status="queued", attempts=t.c.attempts - 1, lease_expires_at=None)
            .returning(t.c.id)
        )
        return result.first() is not None

    def finish(
        self,
        run_id: int,
        attempts: int,
        *,
        status: str,
        pages: Sequence[PageRow],
        chunks: Sequence[ChunkRow],
        paginated: bool,
        truncated: bool,
        page_count: int,
        duration_ms: int,
        errors: Sequence[str] = (),
    ) -> bool:
        """The final transaction of a readable run (``ok`` or ``partial``); False, writing nothing, if fenced out.

        Fence first (the update locks the row), then insert pages and chunks, then move ``is_current``.
        """
        if status not in FINISHED_OK:
            raise ValueError(f"finish takes {FINISHED_OK}; use fail() for {status!r}")
        t = self.table()
        row = self.session.execute(
            update(t)
            .where(self._mine(run_id, attempts))
            .values(
                status=status,
                finished_at=func.now(),
                lease_expires_at=None,
                paginated=paginated,
                truncated=truncated,
                page_count=page_count,
                duration_ms=duration_ms,
                char_count=sum(len(p.text) for p in pages),
                errors=list(errors),
            )
            .returning(t.c.blob_id)
        ).first()
        if row is None:
            return False
        if pages:
            page_rows = [
                {
                    "parse_run_id": run_id,
                    "page_no": p.page_no,
                    "method": p.method,
                    "text": p.text,
                    "markdown": p.markdown,
                    "ocr_confidence": p.ocr_confidence,
                    "char_count": len(p.text),
                }
                for p in pages
            ]
            self.session.execute(insert(_table(ParsedPage)).values(page_rows))
        if chunks:
            chunk_rows = [
                {
                    "parse_run_id": run_id,
                    "chunk_no": c.chunk_no,
                    "page_from": c.page_from,
                    "page_to": c.page_to,
                    "heading_path": list(c.heading_path),
                    "text": c.text,
                    "char_count": len(c.text),
                    "has_ocr": c.has_ocr,
                }
                for c in chunks
            ]
            self.session.execute(insert(_table(TextChunk)).values(chunk_rows))
        self._move_current(run_id, row[0], status)
        return True

    def fail(self, run_id: int, attempts: int, *, status: str, error: str, duration_ms: int) -> bool:
        """End a run without text (``failed``, ``unsupported``, ``too_large`` or ``encrypted``). Fenced; False if fenced out."""
        if status not in REJECTED:
            raise ValueError(f"fail takes {REJECTED}, got {status!r}")
        t = self.table()
        result = self.session.execute(
            update(t)
            .where(self._mine(run_id, attempts))
            .values(status=status, finished_at=func.now(), lease_expires_at=None, error=error, duration_ms=duration_ms)
            .returning(t.c.id)
        )
        return result.first() is not None

    def _mine(self, run_id: int, attempts: int) -> Any:
        """The fence. The token is ``attempts``: another worker that re-claimed the run raised it, so this one is
        out. A lease that expired but was not re-claimed still matches, by design: nobody else holds the run."""
        t = self.table()
        return and_(t.c.id == run_id, t.c.attempts == attempts, t.c.status == "running")

    def _move_current(self, run_id: int, blob_id: int, status: str) -> None:
        """The newest ``ok`` run of the blob is current (this one just finished, so it is the newest); a
        ``partial`` one only while the blob has no ``ok`` run. The partial unique index is not deferrable, so
        the old row is cleared first."""
        t = self.table()
        # Serialise the blob's runs: two engines finishing together would both clear nothing and both set.
        blobs = SQLModel.metadata.tables["blob"]
        self.session.execute(select(blobs.c.id).where(blobs.c.id == blob_id).with_for_update())
        if status == "partial" and self.session.scalar(
            select(exists().where(t.c.blob_id == blob_id, t.c.status == "ok"))
        ):
            return
        self.session.execute(update(t).where(t.c.blob_id == blob_id, t.c.is_current).values(is_current=False))
        self.session.execute(update(t).where(t.c.id == run_id).values(is_current=True))


class TextSearch:
    """Full-text search over current chunks (Q9) and a file's current pages (Q10)."""

    def __init__(self, session: Session) -> None:
        self.session = session

    def in_expediente(self, expediente_id: int, q: str, n: int) -> list[Row[Any]]:
        return list(self.session.execute(self.expediente_statement(expediente_id, q, n)).all())

    def in_blob(self, blob_id: int, q: str, n: int) -> list[Row[Any]]:
        return list(self.session.execute(self.blob_statement(blob_id, q, n)).all())

    @staticmethod
    def expediente_statement(expediente_id: int, q: str, n: int) -> Select[Any]:
        """Q9: one row per matching chunk with every ``document_file`` of the expediente that shares the blob.

        Columns: ``parse_run_id, chunk_no, page_from, page_to, heading_path, rank, file_ids``.
        """
        c, r, f, d = _table(TextChunk), _table(ParseRun), _table(DocumentFile), _table(Document)
        tq = select(func.websearch_to_tsquery(_CONFIG, q).label("q")).subquery("tq")
        tsq = tq.c.q
        return (
            select(
                c.c.parse_run_id,
                c.c.chunk_no,
                c.c.page_from,
                c.c.page_to,
                c.c.heading_path,
                func.ts_rank_cd(c.c.tsv, tsq).label("rank"),
                func.array_agg(aggregate_order_by(f.c.id, f.c.id)).label("file_ids"),
            )
            .select_from(c)
            .join(r, and_(r.c.id == c.c.parse_run_id, r.c.is_current))
            .join(f, f.c.blob_id == r.c.blob_id)
            .join(d, and_(d.c.id == f.c.document_id, d.c.expediente_id == expediente_id))
            .join(tq, true())  # the query is one row: FROM websearch_to_tsquery(...) AS q
            .where(c.c.tsv.op("@@")(tsq))
            .group_by(c.c.id, tsq)
            .order_by(literal_column("rank").desc(), c.c.parse_run_id, c.c.chunk_no)
            .limit(n)
        )

    @staticmethod
    def blob_statement(blob_id: int, q: str, n: int) -> Select[Any]:
        """The same search inside one blob's current run, before any ``document_file`` links exist.

        Columns: ``parse_run_id, chunk_no, page_from, page_to, heading_path, rank``.
        """
        c, r = _table(TextChunk), _table(ParseRun)
        tq = select(func.websearch_to_tsquery(_CONFIG, q).label("q")).subquery("tq")
        tsq = tq.c.q
        return (
            select(
                c.c.parse_run_id,
                c.c.chunk_no,
                c.c.page_from,
                c.c.page_to,
                c.c.heading_path,
                func.ts_rank_cd(c.c.tsv, tsq).label("rank"),
            )
            .select_from(c)
            .join(r, and_(r.c.id == c.c.parse_run_id, r.c.is_current, r.c.blob_id == blob_id))
            .join(tq, true())  # the query is one row: FROM websearch_to_tsquery(...) AS q
            .where(c.c.tsv.op("@@")(tsq))
            .order_by(literal_column("rank").desc(), c.c.parse_run_id, c.c.chunk_no)
            .limit(n)
        )

    def current_pages(self, blob_id: int) -> list[ParsedPage]:
        """Q10: the pages of the blob's current run, in page order."""
        p, r = _table(ParsedPage), _table(ParseRun)
        stmt = (
            select(ParsedPage)
            .join(r, r.c.id == p.c.parse_run_id)
            .where(r.c.blob_id == blob_id, r.c.is_current)
            .order_by(p.c.page_no)
        )
        return list(self.session.scalars(stmt))
