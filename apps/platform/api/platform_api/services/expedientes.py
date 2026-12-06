"""One expediente as the ficha shows it (HIF-51): the e-SEIA listing data the importer wrote,
plus the extracted document pack when the expediente was mined. Nothing is invented here: an
expediente without a committed artifact simply has no pack, and the ficha says so.
"""

from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta

from sqlalchemy.orm import Session

from hif_db.models import INDEX_PROCEEDING_REF, Document, ExpedienteFetch
from hif_db.repositories import ExpedienteFetchRepository, Located, ProjectGroupQueries
from hif_db.repositories.documents import DocumentRepository
from hif_db.service import DatabaseService
from hif_similares.expediente import Expediente, ExpedienteNotAvailableError, load_expediente


class ExpedienteNotFoundError(LookupError):
    """No expediente carries the seia id; the API maps it to 404."""


@dataclass(frozen=True)
class ExpedienteFicha:
    located: Located
    """The extracted document pack; ``None`` while the expediente has not been mined."""
    pack: Expediente | None
    records: list["Record"]


@dataclass(frozen=True)
class Record:
    date: date | None
    kind: str
    title: str
    url: str | None


def document_record(doc: Document, type_name: str | None, file_url: str | None) -> Record:
    """One stored e-SEIA document as a dated record: the ficha and the similares report share it."""
    when = doc.generated_at.date() if doc.generated_at else None
    kind = type_name or "Documento"
    # A document without a direct file still links to its e-SEIA page.
    page = doc.attributes.get("url") if doc.attributes else None
    url = file_url or (page if isinstance(page, str) else None)
    return Record(when, kind, doc.official_number or doc.folio or kind, url)


def sort_records(records: list[Record]) -> list[Record]:
    """By date, undated last."""
    return sorted(records, key=lambda r: (r.date is None, r.date or date.min))


def _records(session: Session, expediente_id: int) -> list[Record]:
    found = DocumentRepository(session).proceeding_records(expediente_id)
    records = [
        Record(p.filed_on, p.kind, p.outcome_stated or p.legal_source or p.source_ref, None)
        for p in found.proceedings
        # The fetched index's container proceeding is not an event of its own (ADR-0036).
        if p.source_ref != INDEX_PROCEEDING_REF
    ]
    records.extend(document_record(row.document, row.type_name, row.url) for row in found.documents)
    return sort_records(records)


def ficha(session: Session, seia_id: int) -> ExpedienteFicha:
    """The expediente's ficha data: never synthesized, only read."""
    located = ProjectGroupQueries(session).locate(seia_id)
    if located is None:
        raise ExpedienteNotFoundError(f"no expediente {seia_id}")
    try:
        pack = load_expediente(str(seia_id))
    except ExpedienteNotAvailableError:
        pack = None
    return ExpedienteFicha(located, pack, _records(session, located.expediente.id))


MAX_PENDING_FETCHES = 50
"""The queue is bounded: past this many pending fetches a new expediente is not enqueued."""


@dataclass(frozen=True)
class FetchState:
    status: str
    documents_total: int | None
    documents_done: int
    error: str | None


STALLED_AFTER = timedelta(minutes=5)
"""A fetch still ``pending`` this long after it was requested, while no worker has run anything for as
long, is reported ``stalled`` (HIF-253): nobody is taking the queue. A backlog behind a live worker stays ``pending``. It is only a reported status; the row stays ``pending`` and a worker may still take it."""


def _reported_status(repo: ExpedienteFetchRepository, row: ExpedienteFetch) -> str:
    requested = row.requested_at
    if row.status != "pending" or row.started_at is not None or requested is None:
        return row.status
    if requested.tzinfo is None:
        requested = requested.replace(tzinfo=UTC)
    if datetime.now(UTC) - requested <= STALLED_AFTER or repo.worker_active_within(STALLED_AFTER):
        return row.status
    return "stalled"


def _state(repo: ExpedienteFetchRepository, row: ExpedienteFetch) -> FetchState:
    return FetchState(_reported_status(repo, row), row.documents_total, row.documents_done, row.error)


def request_if_room(repo: ExpedienteFetchRepository, seia_id: int) -> ExpedienteFetch | None:
    """The expediente's fetch row, enqueuing it when it has none and the queue has room (HIF-228).

    Idempotent: an expediente that already has a row (any status) is returned unchanged. ``None``
    means there is no row and the queue is full.
    """
    row = repo.get(seia_id)
    if row is None and repo.pending_count() < MAX_PENDING_FETCHES:
        row = repo.request(seia_id)
    return row


def fetch_state(db: DatabaseService, found: ExpedienteFicha, seia_id: int) -> FetchState | None:
    """The on-demand fetch of the expediente's index (ADR-0036). An expediente with neither pack nor
    records is enqueued (unless the queue is full); one with a fetch row reports it; else ``None``."""
    needs = found.pack is None and not found.records
    with db.transaction() as session:
        repo = ExpedienteFetchRepository(session)
        row = request_if_room(repo, seia_id) if needs else repo.get(seia_id)
        return _state(repo, row) if row is not None else None


def retry_fetch(db: DatabaseService, seia_id: int) -> FetchState | None:
    """Re-queue a failed or blocked fetch; ``None`` when the expediente has no fetch row."""
    with db.transaction() as session:
        repo = ExpedienteFetchRepository(session)
        row = repo.retry(seia_id)
        return _state(repo, row) if row is not None else None
