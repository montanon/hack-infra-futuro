"""HIF-142: a titular uploads a PDF to a case; it goes to the object store and is listed on the case."""

import hashlib
from typing import cast

import httpx2
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session
from sqlmodel import col

from hif_db.models import Blob, Expediente, ParseRun, Project, SeiaCase
from hif_db.repositories.case_uploads import CaseUploadRepository, Owner, Upload
from hif_documents.storage import MemoryObjectStore, ObjectNotFoundError, blob_key
from platform_api.api.auth import get_authenticator
from platform_api.api.routers.documents import get_object_store
from platform_api.services import case_documents, cases
from platform_api.services import seia_fsm_gen as fsm
from platform_api.services.auth import AuthDisabled
from tests.platform.test_icsara_answers import RoleAuthenticator

PDF = b"%PDF-1.7\n1 0 obj <<>> endobj\ntrailer <<>>\n%%EOF\n"
HEADERS = {"Content-Type": "application/pdf"}


@pytest.fixture
def store() -> MemoryObjectStore:
    return MemoryObjectStore()


@pytest.fixture
def uploads(client: TestClient, store: MemoryObjectStore) -> TestClient:
    cast("FastAPI", client.app).dependency_overrides[get_object_store] = lambda: store
    return client


@pytest.fixture
def case(session: Session) -> SeiaCase:
    project = Project(key="seia:1420", name="Synthetic line")
    session.add(project)
    session.flush()
    expediente = Expediente(project_id=project.id, seia_id=1420, name="Synthetic EIA")
    session.add(expediente)
    session.flush()
    return cases.open_case(session, expediente_id=expediente.id, mode="live", state=fsm.State.AWAITING_ADENDA)


def _post(
    client: TestClient, case_id: int, body: bytes, name: str = "Adenda 1.pdf", kind: str = "adenda"
) -> httpx2.Response:
    return client.post(
        f"/api/cases/{case_id}/documents", params={"name": name, "kind": kind}, content=body, headers=HEADERS
    )


def test_an_uploaded_pdf_is_stored_by_content_and_listed_on_the_case(
    uploads: TestClient, session: Session, store: MemoryObjectStore, case: SeiaCase
) -> None:
    response = _post(uploads, case.id, PDF)

    assert response.status_code == 201
    body = response.json()
    sha = hashlib.sha256(PDF).hexdigest()
    assert (body["name"], body["kind"], body["bytes"], body["sha256"]) == ("Adenda 1.pdf", "adenda", len(PDF), sha)
    assert store.head(blob_key(sha)).bytes == len(PDF)
    assert session.scalars(select(Blob).where(col(Blob.sha256) == sha)).one().key == blob_key(sha)
    listed = uploads.get(f"/api/cases/{case.id}/documents").json()
    assert [d["id"] for d in listed] == [body["id"]]


def test_the_same_file_twice_is_one_document(uploads: TestClient, case: SeiaCase) -> None:
    first = _post(uploads, case.id, PDF).json()
    again = _post(uploads, case.id, PDF)

    assert again.status_code == 201
    assert again.json()["id"] == first["id"]
    assert len(uploads.get(f"/api/cases/{case.id}/documents").json()) == 1


def test_uploading_never_moves_the_case(uploads: TestClient, session: Session, case: SeiaCase) -> None:
    _post(uploads, case.id, PDF)

    session.refresh(case)
    assert (case.state, case.version) == (fsm.State.AWAITING_ADENDA, 0)


def test_a_case_with_no_uploads_lists_nothing(uploads: TestClient, case: SeiaCase) -> None:
    assert uploads.get(f"/api/cases/{case.id}/documents").json() == []


@pytest.mark.parametrize(
    ("body", "status"),
    [(b"", 422), (b"PK\x03\x04 not a pdf", 415)],
)
def test_empty_and_non_pdf_bodies_are_refused_and_nothing_is_stored(
    uploads: TestClient, store: MemoryObjectStore, case: SeiaCase, body: bytes, status: int
) -> None:
    response = _post(uploads, case.id, body)

    assert response.status_code == status
    assert uploads.get(f"/api/cases/{case.id}/documents").json() == []


def test_a_file_over_the_limit_is_413(uploads: TestClient, case: SeiaCase, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(case_documents, "MAX_BYTES", len(PDF) - 1)

    assert _post(uploads, case.id, PDF).status_code == 413


def test_an_unknown_case_is_404(uploads: TestClient) -> None:
    assert _post(uploads, 999999999, PDF).status_code == 404
    assert uploads.get("/api/cases/999999999/documents").status_code == 404


def test_an_unconfigured_store_is_503(client: TestClient, case: SeiaCase, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("OBJECT_STORE_KIND", raising=False)
    monkeypatch.chdir("/")  # no .env to read the kind from
    from platform_api.api.routers import documents

    documents._store.cache_clear()  # the cached store is process state under test
    try:
        assert _post(client, case.id, PDF).status_code == 503
    finally:
        documents._store.cache_clear()  # leave no store cached for other tests


def test_each_upload_shows_its_parse_state(uploads: TestClient, session: Session, case: SeiaCase) -> None:
    created = _post(uploads, case.id, PDF).json()
    assert (created["parse_status"], created["page_count"]) == ("not_queued", None)
    assert uploads.get(f"/api/cases/{case.id}/documents").json()[0]["parse_status"] == "not_queued"

    blob = session.scalars(select(Blob).where(col(Blob.sha256) == created["sha256"])).one()
    old = ParseRun(blob_id=blob.id, engine_sha256="0" * 64, config_sha256="0" * 64, schema_version=1, status="failed")
    current = ParseRun(
        blob_id=blob.id,
        engine_sha256="1" * 64,
        config_sha256="0" * 64,
        schema_version=1,
        status="ok",
        page_count=12,
        is_current=True,
    )
    session.add_all([current, old])  # the current run wins even when an older-looking one is newer
    session.flush()

    [listed] = uploads.get(f"/api/cases/{case.id}/documents").json()
    assert (listed["parse_status"], listed["page_count"]) == ("ok", 12)


def test_an_upload_needs_a_signed_in_caller(uploads: TestClient, store: MemoryObjectStore, case: SeiaCase) -> None:
    cast("FastAPI", uploads.app).dependency_overrides[get_authenticator] = AuthDisabled

    response = _post(uploads, case.id, PDF)

    assert response.status_code == 503  # authentication not configured: no anonymous writes
    with pytest.raises(ObjectNotFoundError):
        store.head(blob_key(hashlib.sha256(PDF).hexdigest()))


def test_the_same_pdf_on_two_cases_is_one_blob_and_two_documents(
    uploads: TestClient, session: Session, case: SeiaCase
) -> None:
    project = Project(key="seia:1421", name="Another line")
    session.add(project)
    session.flush()
    other = cases.open_case(session, project_id=project.id, mode="simulation", state=fsm.State.AWAITING_ADENDA)

    first = _post(uploads, case.id, PDF)
    second = _post(uploads, other.id, PDF)

    assert (first.status_code, second.status_code) == (201, 201)
    assert first.json()["id"] != second.json()["id"]
    assert len(session.scalars(select(Blob).where(col(Blob.sha256) == first.json()["sha256"])).all()) == 1


def test_a_file_uploaded_as_other_then_filed_as_the_adenda_is_the_adenda(uploads: TestClient, case: SeiaCase) -> None:
    _post(uploads, case.id, PDF, kind="other")

    again = _post(uploads, case.id, PDF, kind="adenda")

    assert again.json()["kind"] == "adenda"
    assert [d["kind"] for d in uploads.get(f"/api/cases/{case.id}/documents").json()] == ["adenda"]


def test_a_concurrent_duplicate_returns_the_first_upload_not_a_500(
    uploads: TestClient, case: SeiaCase, monkeypatch: pytest.MonkeyPatch
) -> None:
    first = _post(uploads, case.id, PDF).json()
    real_find = CaseUploadRepository.find
    calls = 0

    def find_missing_once(self: CaseUploadRepository, owner: Owner, case_id: int, sha256: str) -> Upload | None:
        nonlocal calls
        calls += 1
        return None if calls == 1 else real_find(self, owner, case_id, sha256)

    monkeypatch.setattr(CaseUploadRepository, "find", find_missing_once)  # the other request has not committed yet

    again = _post(uploads, case.id, PDF)

    assert again.status_code == 201
    assert again.json()["id"] == first["id"]


@pytest.mark.parametrize("group", ["vecino", "evaluador", "no-role"])
def test_only_the_titular_uploads_to_a_case(uploads: TestClient, case: SeiaCase, group: str) -> None:
    cast("FastAPI", uploads.app).dependency_overrides[get_authenticator] = lambda: RoleAuthenticator(group)
    assert _post(uploads, case.id, PDF).status_code == 403
    assert uploads.get(f"/api/cases/{case.id}/documents").json() == []


def test_the_titular_uploads_to_a_live_case(uploads: TestClient, case: SeiaCase) -> None:
    cast("FastAPI", uploads.app).dependency_overrides[get_authenticator] = lambda: RoleAuthenticator("titular")
    assert _post(uploads, case.id, PDF).status_code == 201


def test_a_real_expediente_replay_takes_no_uploads(uploads: TestClient, session: Session, case: SeiaCase) -> None:
    case.mode = "replay"
    session.flush()
    assert _post(uploads, case.id, PDF).status_code == 409
    assert uploads.get(f"/api/cases/{case.id}/documents").json() == []
