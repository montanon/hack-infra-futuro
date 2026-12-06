"""A case's uploaded documents (HIF-142): upload a PDF to the object store, list what was uploaded.

The upload's body is the PDF itself (``Content-Type: application/pdf``), streamed and hashed as it
arrives, so no multipart parser is needed and the file is never held whole in memory.
"""

from datetime import datetime
from functools import lru_cache
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Path, Query, Request, status
from fastapi.concurrency import run_in_threadpool
from pydantic import BaseModel, Field, ValidationError

from hif_db.repositories.case_uploads import Upload
from hif_documents.settings import object_store_from_settings
from hif_documents.storage import ObjectStore
from platform_api.api.auth import CallerDep
from platform_api.api.deps import UNAUTHENTICATED, DbDep, ReadDep
from platform_api.api.routers.cases import READ_ONLY, READ_ONLY_MODE
from platform_api.services import auth, case_documents, cases
from platform_api.services.case_documents import NOT_QUEUED, DocumentKind, ParseState

router = APIRouter(tags=["documents"])
CaseId = Annotated[int, Path(ge=1, le=2**63 - 1)]


@lru_cache(maxsize=1)
def _store() -> ObjectStore:
    return object_store_from_settings()


def get_object_store() -> ObjectStore:
    """FastAPI dependency: the object store the environment describes (``OBJECT_STORE_KIND``)."""
    try:
        return _store()
    except ValidationError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="El almacenamiento de documentos no está configurado.",
        ) from exc


StoreDep = Annotated[ObjectStore, Depends(get_object_store)]


class CaseDocumentOut(BaseModel):
    id: int
    name: str = Field(description="The file's name as uploaded.")
    kind: DocumentKind
    bytes: int
    sha256: str
    uploaded_at: datetime
    parse_status: str = Field(
        description="docparse's progress: not_queued, queued, running, ok, partial, failed, unsupported, "
        "too_large or encrypted."
    )
    page_count: int | None = Field(description="Pages in the file, once a parse has finished.")


def _out(upload: Upload, parse: ParseState = NOT_QUEUED) -> CaseDocumentOut:
    file, document = upload.file, upload.document
    kind: DocumentKind = "adenda" if document.attributes.get("kind") == "adenda" else "other"
    return CaseDocumentOut(
        id=document.id,
        name=file.original_name or file.path.rsplit("/", 1)[-1],
        kind=kind,
        bytes=file.bytes or 0,
        sha256=file.sha256 or "",
        uploaded_at=document.generated_at or document.created_at,
        parse_status=parse.status,
        page_count=parse.page_count,
    )


@router.get(
    "/cases/{case_id}/documents",
    operation_id="listCaseDocuments",
    responses={404: {"description": "No such case"}},
)
def list_case_documents(case_id: CaseId, session: ReadDep) -> list[CaseDocumentOut]:
    """The documents uploaded to the case through the platform, newest first."""
    try:
        return [_out(item.upload, item.parse) for item in case_documents.list_for_case(session, case_id)]
    except cases.CaseNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc


@router.post(
    "/cases/{case_id}/documents",
    operation_id="uploadCaseDocument",
    status_code=status.HTTP_201_CREATED,
    openapi_extra={
        "requestBody": {
            "required": True,
            "content": {"application/pdf": {"schema": {"type": "string", "format": "binary"}}},
        }
    },
    responses={
        **UNAUTHENTICATED,
        403: {"description": "Only the titular uploads to a case"},
        404: {"description": "No such case"},
        409: {"description": "The case is a read-only replay of a real expediente"},
        413: {"description": "Larger than 200 MB"},
        415: {"description": "Not a PDF"},
        422: {"description": "Empty file or bad name"},
        503: {"description": "The object store or authentication is not configured"},
    },
)
async def upload_case_document(
    *,
    case_id: CaseId,
    request: Request,
    db: DbDep,
    store: StoreDep,
    caller: CallerDep,
    name: Annotated[str, Query(min_length=1, max_length=255)],
    kind: DocumentKind = "other",
) -> CaseDocumentOut:
    """Upload one PDF to the case. The same file sent again to the same case returns the first upload.
    It never moves the case: filing an Adenda is its own kernel step (``POST /cases/{id}/events``)."""
    if not auth.may_act_as(caller, "titular"):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Solo el titular sube documentos al caso")
    with db.transaction() as session:
        try:
            mode = cases.get_case(session, case_id).mode
        except cases.CaseNotFoundError as exc:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    if mode == READ_ONLY_MODE:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=READ_ONLY)
    try:
        received = await case_documents.receive(request.stream())
    except case_documents.TooLargeError as exc:
        raise HTTPException(status_code=status.HTTP_413_CONTENT_TOO_LARGE, detail=str(exc)) from exc
    except case_documents.NotAPdfError as exc:
        raise HTTPException(status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE, detail=str(exc)) from exc
    except case_documents.EmptyUploadError as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(exc)) from exc
    try:
        upload = await run_in_threadpool(case_documents.upload, db, store, case_id, received, name=name, kind=kind)
    except cases.CaseNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    finally:
        received.file.close()
    return _out(upload)
