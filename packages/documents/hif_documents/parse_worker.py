"""The parse worker: blobs in the object store → docparse → pages and chunks in Postgres (design §5.6b).

One ``parse_run`` per (blob, docparse engine, docparse config). The worker claims a run with a lease, streams
the blob to docparse window by window (500 pages at a time, so the largest files fit), chunks the pages and
writes pages and chunks in one fenced transaction. docparse's answer decides the rest:

* final errors (unsupported, too large, encrypted, unparseable) end the run with that status;
* retryable errors spend an attempt (the run is claimable again at once; the third failure is final);
* busy or starting releases the run without spending an attempt.
"""

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import timedelta
from decimal import Decimal

from sqlalchemy import select
from sqlmodel import col

from hif_db.models import Blob, ParseRun
from hif_db.repositories import ChunkRow, PageRow, ParseRunRepository
from hif_db.service import DatabaseService
from hif_documents import sniff
from hif_documents.chunking import chunk
from hif_documents.docparse import DEFAULT_MAX_PAGES, Docparse, DocparseError, Engine, Outcome, ParseResult
from hif_documents.pages import TextPage
from hif_documents.storage import ObjectStore

# What docparse reads; it answers 415 for the rest (XML acts, archives, plain text).
PARSEABLE = (sniff.PDF, sniff.HTML, sniff.OOXML, sniff.ODF, sniff.PNG, sniff.JPEG, sniff.TIFF)
MAX_ATTEMPTS = 3


@dataclass(frozen=True, slots=True)
class Claimed:
    run_id: int
    attempts: int
    blob_key: str
    blob_bytes: int
    blob_sha256: str
    engine_sha256: str
    config_sha256: str


@dataclass(frozen=True, slots=True)
class RunOutcome:
    run_id: int
    status: str  # ok, partial, a final error status, "released" or "retry"
    pages: int = 0
    chunks: int = 0


class ParseWorker:
    def __init__(
        self,
        db: DatabaseService,
        store: ObjectStore,
        docparse: Docparse,
        *,
        lease: timedelta = timedelta(minutes=20),
        window: int = DEFAULT_MAX_PAGES,
    ) -> None:
        self._db = db
        self._store = store
        self._docparse = docparse
        self._lease = lease
        self._window = window

    def queue_current_engine(self) -> int:
        """Queue a run for every parseable blob that has none for docparse's current engine and config."""
        engine = self._docparse.version()
        with self._db.transaction() as session:
            blob_ids = list(session.scalars(select(col(Blob.id)).where(col(Blob.content_type).in_(PARSEABLE))))
            return ParseRunRepository(session).queue(
                blob_ids,
                engine=dict(engine.engine),
                engine_sha256=engine.engine_sha256,
                config_sha256=engine.config_sha256,
                schema_version=1,
            )

    def run_until_empty(self) -> list[RunOutcome]:
        outcomes: list[RunOutcome] = []
        while (outcome := self.run_next()) is not None:
            outcomes.append(outcome)
            if outcome.status == "released":  # docparse is busy: stop and let the caller come back later
                break
        return outcomes

    def run_next(self) -> RunOutcome | None:
        claimed = self._claim()
        if claimed is None:
            return None
        try:
            result = self._parse(claimed)
        except DocparseError as error:
            return self._after_error(claimed, error)
        except ValueError:  # a response this client cannot read (another schema version): final, not retried
            return self._end(claimed, "failed", "unreadable_response")
        if (result.engine.engine_sha256, result.engine.config_sha256) != (
            claimed.engine_sha256,
            claimed.config_sha256,
        ):
            # docparse was upgraded after this run was queued: its text belongs to another run.
            return self._end(claimed, "failed", "engine_changed")
        return self._store_result(claimed, result)

    # ── steps ────────────────────────────────────────────────────────────────────

    def _claim(self) -> Claimed | None:
        with self._db.transaction() as session:
            got = ParseRunRepository(session).claim_next(self._lease)
            if got is None:
                return None
            run_id, attempts = got
            run, blob = session.execute(
                select(ParseRun, Blob)
                .join(Blob, col(Blob.id) == col(ParseRun.blob_id))
                .where(col(ParseRun.id) == run_id)
            ).one()
            return Claimed(run_id, attempts, blob.key, blob.bytes, blob.sha256, run.engine_sha256, run.config_sha256)

    def _parse(self, claimed: Claimed) -> ParseResult:
        """Every window of the file, as one result: pages in order, partial if any window was."""
        first_page, results = 1, []
        while True:
            with self._store.open(claimed.blob_key) as body:
                result = self._docparse.parse(
                    body,
                    size=claimed.blob_bytes,
                    sha256=claimed.blob_sha256,
                    first_page=first_page,
                    max_pages=self._window,
                )
            results.append(result)
            if not result.truncated:
                break
            first_page += self._window
            self._renew(claimed)
        return _merged(results)

    def _renew(self, claimed: Claimed) -> None:
        with self._db.transaction() as session:
            if not ParseRunRepository(session).renew(claimed.run_id, claimed.attempts, self._lease):
                raise _FencedOutError

    def _store_result(self, claimed: Claimed, result: ParseResult) -> RunOutcome:
        pages = list(result.pages)
        chunks = chunk(pages)
        with self._db.transaction() as session:
            written = ParseRunRepository(session).finish(
                claimed.run_id,
                claimed.attempts,
                status=result.status,
                pages=[_page_row(p) for p in pages],
                chunks=[
                    ChunkRow(c.chunk_no, c.page_from, c.page_to, list(c.heading_path), c.text, c.has_ocr)
                    for c in chunks
                ],
                paginated=result.paginated,
                truncated=False,  # every window was read
                page_count=result.page_count,
                duration_ms=result.duration_ms,
                errors=list(result.errors),
            )
        status = result.status if written else "fenced"
        return RunOutcome(claimed.run_id, status, len(pages), len(chunks))

    def _after_error(self, claimed: Claimed, error: DocparseError) -> RunOutcome:
        if error.outcome is Outcome.WAIT:
            with self._db.transaction() as session:
                ParseRunRepository(session).release(claimed.run_id, claimed.attempts)
            return RunOutcome(claimed.run_id, "released")
        if error.outcome is Outcome.RETRY and claimed.attempts < MAX_ATTEMPTS:
            with self._db.transaction() as session:  # expire the lease now: the next claim spends an attempt
                ParseRunRepository(session).renew(claimed.run_id, claimed.attempts, timedelta(0))
            return RunOutcome(claimed.run_id, "retry")
        return self._end(claimed, error.final_status, error.error)

    def _end(self, claimed: Claimed, status: str, error: str) -> RunOutcome:
        with self._db.transaction() as session:
            ParseRunRepository(session).fail(
                claimed.run_id, claimed.attempts, status=status, error=error, duration_ms=0
            )
        return RunOutcome(claimed.run_id, status)


class _FencedOutError(DocparseError):
    """Another worker took the run while this one parsed: a retry that spends nothing more of this worker."""

    def __init__(self) -> None:
        super().__init__(503, "fenced_out")


def _merged(results: Sequence[ParseResult]) -> ParseResult:
    first = results[0]
    engines = {(r.engine.engine_sha256, r.engine.config_sha256) for r in results}
    if len(engines) != 1:
        raise DocparseError(502, "engine_changed_between_windows")
    return ParseResult(
        schema_version=first.schema_version,
        engine=Engine(engine=first.engine.engine, config_sha256=first.engine.config_sha256),
        status="partial" if any(r.status == "partial" for r in results) else "ok",
        paginated=first.paginated,
        page_count=first.page_count,
        truncated=False,
        pages=[p for r in results for p in r.pages],
        errors=[e for r in results for e in r.errors],
        duration_ms=sum(r.duration_ms for r in results),
    )


def _page_row(page: TextPage) -> PageRow:
    confidence = None if page.ocr_confidence is None else Decimal(str(round(page.ocr_confidence, 3)))
    return PageRow(
        page_no=page.page_no,
        method="ocr" if page.ocr else "text",
        text=page.text,
        markdown=page.markdown,
        ocr_confidence=confidence if page.ocr else None,
    )
