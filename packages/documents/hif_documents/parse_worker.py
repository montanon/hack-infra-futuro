"""The parse worker: blobs in the object store → docparse → pages and chunks in Postgres (design §5.6b).

One ``parse_run`` per (blob, docparse engine, docparse config). The worker claims a run with a lease, streams
the blob to docparse window by window (500 pages at a time, so the largest files fit), chunks the pages and
writes pages and chunks in one fenced transaction. docparse's answer decides the rest:

* final errors (unsupported, too large, encrypted, unparseable) end the run with that status;
* retryable errors spend an attempt; the run waits out a backoff lease (``Retry-After`` or 30 s per attempt)
  and the third failure is final;
* busy, starting or unreachable releases the run without spending an attempt, and the CLI stops;
* anything else that goes wrong with one file (a bad response, a database refusal) is retried like a 5xx, so
  one poison file never stops the queue.

Windows are checked: pages contiguous from 1, the same ``page_count`` and engine in every window, at most
``ceil(page_count / window)`` calls. A window that breaks this fails the run (``inconsistent_windows``).
"""

import math
from collections.abc import Sequence
from dataclasses import replace
from datetime import timedelta
from decimal import Decimal

from sqlalchemy import select
from sqlmodel import col

from hif_db.models import Blob, ParseRun
from hif_db.models.document_text import MAX_ATTEMPTS
from hif_db.repositories import ChunkRow, PageRow, ParseRunRepository
from hif_db.service import DatabaseService
from hif_documents import sniff
from hif_documents.chunking import chunk
from hif_documents.docparse import DEFAULT_MAX_PAGES, UNREACHABLE, Docparse, DocparseError, Outcome, ParseResult
from hif_documents.pages import TextPage
from hif_documents.runs import UNPACK, Claimed, FencedOutError, InconsistentError, RunOutcome
from hif_documents.storage import ObjectStore
from hif_documents.unpack_worker import ArchiveUnpack, queue_archives

# What docparse parses (output "4": signed XML acts and KMZ since HIF-152); archives are unpacked instead.
PARSEABLE = (sniff.PDF, sniff.HTML, sniff.OOXML, sniff.ODF, sniff.PNG, sniff.JPEG, sniff.TIFF, sniff.XML, sniff.KMZ)
BACKOFF_PER_ATTEMPT = timedelta(seconds=30)


class ParseWorker:
    def __init__(
        self,
        db: DatabaseService,
        store: ObjectStore,
        docparse: Docparse,
        *,
        lease: timedelta = timedelta(minutes=20),
        window: int = DEFAULT_MAX_PAGES,
        unpack: ArchiveUnpack | None = None,
    ) -> None:
        if not 1 <= window <= DEFAULT_MAX_PAGES:
            raise ValueError(f"window must be 1..{DEFAULT_MAX_PAGES}: docparse serves at most that many pages")
        self._db = db
        self._store = store
        self._docparse = docparse
        self._lease = lease
        self._window = window
        self._unpack = unpack  # archives (HIF-173); without it an archive's run is released untouched

    def queue_current_engine(self) -> int:
        """Queue a run for every parseable blob that has none for docparse's current engine and config, and,
        when this worker unpacks, an unpack for every archive blob."""
        engine = self._docparse.version()
        with self._db.transaction() as session:
            blob_ids = list(session.scalars(select(col(Blob.id)).where(col(Blob.content_type).in_(PARSEABLE))))
            queued = ParseRunRepository(session).queue(
                blob_ids,
                engine=dict(engine.engine),
                engine_sha256=engine.engine_sha256,
                config_sha256=engine.config_sha256,
                schema_version=1,
            )
            if self._unpack is not None:
                queued += queue_archives(session, engine)
            return queued

    def run_until_empty(self) -> list[RunOutcome]:
        """Claim and parse until no run is claimable, or until docparse is busy or unreachable."""
        outcomes: list[RunOutcome] = []
        while (outcome := self.run_next()) is not None:
            outcomes.append(outcome)
            if outcome.status == "released":
                break
        return outcomes

    def run_next(self) -> RunOutcome | None:
        claimed = self._claim()
        if claimed is None:
            return None
        try:
            return self._work(claimed)
        except FencedOutError:
            return RunOutcome(claimed.run_id, "fenced")
        except InconsistentError as error:
            return self._end(claimed, "failed", error.code)
        except Exception as error:  # noqa: BLE001  # one poison file (store, database) must not stop the queue
            return self._after_error(claimed, _as_docparse_error(error))

    # ── steps ────────────────────────────────────────────────────────────────────

    def _work(self, claimed: Claimed) -> RunOutcome:
        if claimed.operation != UNPACK:
            return self._store_result(claimed, self._parse(claimed))
        if self._unpack is None:  # an archive run reached a worker that does not unpack: give it back
            return self._after_error(claimed, DocparseError(UNREACHABLE, "no_unpacker"))
        return self._unpack.run(claimed)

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
            return Claimed(
                run_id,
                attempts,
                blob.id,
                blob.key,
                blob.bytes,
                blob.sha256,
                run.engine_sha256,
                run.config_sha256,
                operation=str(run.engine.get("operation", "parse")),
            )

    def _parse(self, claimed: Claimed) -> ParseResult:
        """Every window of the file, checked and merged into one result."""
        results: list[ParseResult] = []
        next_page = 1
        while True:
            with self._store.open(claimed.blob_key) as body:
                result = self._docparse.parse(
                    body,
                    size=claimed.blob_bytes,
                    sha256=claimed.blob_sha256,
                    first_page=next_page,
                    max_pages=self._window,
                )
            _check_window(claimed, result, results[0] if results else None, next_page)
            results.append(result)
            if not result.truncated:
                break
            if len(results) >= math.ceil(result.page_count / self._window):
                raise InconsistentError("inconsistent_windows")  # more windows than the file can have
            next_page += len(result.pages)
            self._renew(claimed)
        return _merged(results)

    def _renew(self, claimed: Claimed) -> None:
        with self._db.transaction() as session:
            if not ParseRunRepository(session).renew(claimed.run_id, claimed.attempts, self._lease):
                raise FencedOutError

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
        return RunOutcome(claimed.run_id, result.status if written else "fenced", len(pages), len(chunks))

    def _after_error(self, claimed: Claimed, error: DocparseError) -> RunOutcome:
        if error.outcome is Outcome.WAIT:
            with self._db.transaction() as session:
                released = ParseRunRepository(session).release(claimed.run_id, claimed.attempts)
            return RunOutcome(claimed.run_id, "released" if released else "fenced")
        if error.outcome is Outcome.RETRY and claimed.attempts < MAX_ATTEMPTS:
            backoff = max(timedelta(seconds=error.retry_after_s), BACKOFF_PER_ATTEMPT * claimed.attempts)
            with self._db.transaction() as session:  # the run is claimable again when this lease ends
                renewed = ParseRunRepository(session).renew(claimed.run_id, claimed.attempts, backoff)
            return RunOutcome(claimed.run_id, "retry" if renewed else "fenced")
        return self._end(claimed, error.final_status, error.error)

    def _end(self, claimed: Claimed, status: str, error: str) -> RunOutcome:
        with self._db.transaction() as session:
            ended = ParseRunRepository(session).fail(
                claimed.run_id, claimed.attempts, status=status, error=error, duration_ms=0
            )
        return RunOutcome(claimed.run_id, status if ended else "fenced")


def _as_docparse_error(error: Exception) -> DocparseError:
    if isinstance(error, DocparseError):
        return error
    if isinstance(error, ValueError):  # a response this client cannot read: retried, then failed
        return DocparseError(502, "unreadable_response")
    return DocparseError(500, f"worker:{type(error).__name__}")  # the class only: messages can hold text


def _check_window(claimed: Claimed, result: ParseResult, first: ParseResult | None, first_page: int) -> None:
    """Fail fast: a window of another engine, another file length, or pages that do not follow on."""
    if (result.engine.engine_sha256, result.engine.config_sha256) != (claimed.engine_sha256, claimed.config_sha256):
        raise InconsistentError("engine_changed")  # docparse was upgraded after this run was queued
    if first is not None and result.page_count != first.page_count:
        raise InconsistentError("inconsistent_windows")
    numbers = [p.page_no for p in result.pages]
    if numbers != list(range(first_page, first_page + len(numbers))):
        raise InconsistentError("inconsistent_windows")
    if result.truncated and not numbers:
        raise InconsistentError("inconsistent_windows")  # "more follows" with nothing here would never end


def _merged(results: Sequence[ParseResult]) -> ParseResult:
    pages = [p for r in results for p in r.pages]
    errors = [e for r in results for e in r.errors]
    partial = any(r.status == "partial" for r in results)
    if results[0].paginated and len(pages) < results[0].page_count:  # docparse left pages out: say so
        partial, errors = True, [*errors, "missing_pages"]
    return replace(
        results[0],
        status="partial" if partial else "ok",
        truncated=False,
        pages=pages,
        errors=errors,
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
