"""HIF-228: the worker, with a fake page source (no network), against the test database."""

from pathlib import Path

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session
from sqlmodel import col

from hif_db.models import Document, Expediente, ExpedienteFetch, Project
from hif_db.repositories import DocumentRepository, ExpedienteFetchRepository
from hif_seia_fetch.browser import FetchError
from hif_seia_fetch.worker import INDEX_URL, process_next

FIXTURES = Path(__file__).parent / "fixtures"
SEIA_ID = 2161802015


class FakePageSource:
    def __init__(self, html: str | None = None, error: str | None = None) -> None:
        self.html = html
        self.error = error
        self.urls: list[str] = []

    def get(self, url: str) -> str:
        self.urls.append(url)
        if self.error:
            raise FetchError(self.error)
        assert self.html is not None
        return self.html


def _html(name: str) -> str:
    return (FIXTURES / name).read_text(encoding="utf-8")


def _expediente(session: Session) -> Expediente:
    project = Project(key=f"seia:{SEIA_ID}", name="Demo")
    session.add(project)
    session.flush()
    expediente = Expediente(project_id=project.id, seia_id=SEIA_ID, name="Demo")
    session.add(expediente)
    session.flush()
    return expediente


def test_a_pending_job_is_fetched_stored_and_done(session: Session) -> None:
    expediente = _expediente(session)
    repo = ExpedienteFetchRepository(session)
    job = repo.request(SEIA_ID)
    source = FakePageSource(_html("index_current.html"))

    assert process_next(session, source) is True

    assert source.urls == [INDEX_URL.format(seia_id=SEIA_ID)]
    session.refresh(job)
    assert (job.status, job.documents_total, job.documents_done, job.error) == ("done", 3, 3, None)
    records = DocumentRepository(session).proceeding_records(expediente.id)
    assert len(records.proceedings) == 1
    assert len(records.documents) == 3


def test_every_row_is_listed_with_its_file_url(session: Session) -> None:
    expediente = _expediente(session)
    ExpedienteFetchRepository(session).request(SEIA_ID)

    process_next(session, FakePageSource(_html("index_current.html")))

    docs = DocumentRepository(session).proceeding_records(expediente.id).documents
    assert [d.document.source_ref for d in docs] == ["evaluacion/1", "evaluacion/2", "evaluacion/3"]
    assert [d.url for d in docs] == [
        None,
        "https://firma.sea.gob.cl/publicaciones/2024/04/20/1713600000_2161802100",
        None,
    ]


def test_rerunning_the_same_expediente_inserts_nothing_new(session: Session) -> None:
    expediente = _expediente(session)
    repo = ExpedienteFetchRepository(session)
    repo.request(SEIA_ID)
    process_next(session, FakePageSource(_html("index_current.html")))
    first = session.scalar(
        select(func.count()).select_from(Document).where(col(Document.expediente_id) == expediente.id)
    )

    job = repo.get(SEIA_ID)
    assert job is not None
    session.execute(delete(ExpedienteFetch).where(col(ExpedienteFetch.seia_id) == SEIA_ID))
    session.expire_all()
    job = repo.request(SEIA_ID)
    assert job.status == "pending"
    process_next(session, FakePageSource(_html("index_current.html")))

    again = session.scalar(
        select(func.count()).select_from(Document).where(col(Document.expediente_id) == expediente.id)
    )
    assert first == again == 3
    assert len(DocumentRepository(session).proceeding_records(expediente.id).proceedings) == 1
    assert (job.status, job.documents_done) == ("done", 3)


def test_the_challenge_page_blocks_the_job(session: Session) -> None:
    expediente = _expediente(session)
    job = ExpedienteFetchRepository(session).request(SEIA_ID)

    process_next(session, FakePageSource(_html("challenge.html")))

    session.refresh(job)
    assert (job.status, job.error) == ("blocked", "anti-bot challenge")
    assert DocumentRepository(session).proceeding_records(expediente.id).documents == []


def test_an_expediente_outside_the_inventory_fails(session: Session) -> None:
    job = ExpedienteFetchRepository(session).request(SEIA_ID)
    source = FakePageSource(_html("index_current.html"))

    process_next(session, source)

    session.refresh(job)
    assert (job.status, job.error) == ("failed", "expediente no está en el inventario")
    assert source.urls == []


def test_a_fetch_error_fails_the_job_with_its_message(session: Session) -> None:
    _expediente(session)
    job = ExpedienteFetchRepository(session).request(SEIA_ID)

    process_next(session, FakePageSource(error="HTTP 500 for x"))

    session.refresh(job)
    assert (job.status, job.error) == ("failed", "HTTP 500 for x")


def test_an_empty_queue_does_nothing(session: Session) -> None:
    assert process_next(session, FakePageSource("")) is False


def test_the_ficha_lists_the_fetched_documents_with_their_page_or_file_link(session: Session) -> None:
    from platform_api.services import expedientes

    _expediente(session)
    ExpedienteFetchRepository(session).request(SEIA_ID)
    process_next(session, FakePageSource(_html("index_current.html")))

    records = expedientes.ficha(session, SEIA_ID).records

    # The index's container proceeding is not a timeline event; each document is (ADR-0036).
    assert len(records) == 3
    # Row 1 links its document page, row 2 a direct file; row 3 has no link in the index.
    assert sorted(r.url is not None for r in records) == [False, True, True]


def test_rerunning_fills_a_date_the_first_run_missed(session: Session) -> None:
    expediente = _expediente(session)
    repo = ExpedienteFetchRepository(session)
    job = repo.request(SEIA_ID)
    undated = _html("index_current.html").replace("11/04/2024 09:15:30", "")
    process_next(session, FakePageSource(undated))
    job.status = "failed"
    repo.retry(SEIA_ID)

    process_next(session, FakePageSource(_html("index_current.html")))

    docs = DocumentRepository(session).proceeding_records(expediente.id).documents
    first = next(d.document for d in docs if d.document.source_ref == "evaluacion/1")
    assert first.generated_at is not None


def test_a_file_another_expediente_already_links_does_not_fail_the_job(session: Session) -> None:
    """The e-SEIA links one resolution PDF from several expedientes; document_file is unique per (storage, path)."""
    _expediente(session)
    other = Expediente(project_id=_expediente_project(session), seia_id=SEIA_ID + 1, name="Other")
    session.add(other)
    session.flush()
    repo = ExpedienteFetchRepository(session)
    repo.request(SEIA_ID + 1)
    process_next(session, FakePageSource(_html("index_current.html")))
    job = repo.request(SEIA_ID)

    process_next(session, FakePageSource(_html("index_current.html")))

    session.refresh(job)
    assert (job.status, job.documents_done, job.error) == ("done", 3, None)


def _expediente_project(session: Session) -> int:
    project = Project(key=f"seia:{SEIA_ID + 1}", name="Other")
    session.add(project)
    session.flush()
    return project.id
