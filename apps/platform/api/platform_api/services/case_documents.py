"""Documents a titular uploads to a case (HIF-142): the PDF goes to the object store through the blob
layer (HIF-104, ``hif_documents.storage``), and the database records its ``blob``, ``document`` and
``document_file``. Nothing here moves the case: filing an Adenda is a separate kernel step (ADR-0018).
"""

import hashlib
import tempfile
import unicodedata
from collections.abc import AsyncIterator
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import BinaryIO, Literal, cast

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from hif_db.models import Blob, Document, DocumentFile, ParseRun
from hif_db.repositories import BlobRepository
from hif_db.repositories.case_uploads import CaseUploadRepository, Owner, Upload, upload_ref
from hif_db.service import DatabaseService
from hif_documents.storage import ObjectStore, StoredObject, blob_key
from platform_api.services import cases

PDF = "application/pdf"
PDF_MAGIC = b"%PDF-"
MAX_BYTES = 200 * 1024 * 1024  # the largest SEIA PDF on record is 162 MB
_SPOOL = 8 * 1024 * 1024
STORAGE = "object-store"

type DocumentKind = Literal["adenda", "other"]


class NotAPdfError(ValueError):
    """The bytes do not start like a PDF; the API maps it to 415."""


class EmptyUploadError(ValueError):
    """No bytes were sent; the API maps it to 422."""


class TooLargeError(ValueError):
    """More than ``MAX_BYTES``; the API maps it to 413."""


@dataclass(frozen=True, slots=True)
class Received:
    """An upload spooled to a temporary file and hashed while it arrived."""

    file: BinaryIO
    size: int
    sha256: str


async def receive(chunks: AsyncIterator[bytes]) -> Received:
    """Spool the request body (memory, then disk past 8 MB) and hash it on the way; never the whole
    file in memory. The caller closes ``file``."""
    spool = tempfile.SpooledTemporaryFile(max_size=_SPOOL)  # noqa: SIM115  # closed by the caller
    digest = hashlib.sha256()
    size = 0
    async for chunk in chunks:
        size += len(chunk)
        if size > MAX_BYTES:
            spool.close()
            raise TooLargeError(f"más de {MAX_BYTES // (1024 * 1024)} MB")
        digest.update(chunk)
        spool.write(chunk)
    spool.seek(0)
    if size == 0:
        spool.close()
        raise EmptyUploadError("el archivo está vacío")
    if spool.read(len(PDF_MAGIC)) != PDF_MAGIC:
        spool.close()
        raise NotAPdfError("el archivo no es un PDF")
    spool.seek(0)
    # A SpooledTemporaryFile has the read/seek/close surface the store uses; it is not a BinaryIO subclass.
    return Received(cast("BinaryIO", spool), size, digest.hexdigest())


def _owner(session: Session, case_id: int) -> Owner:
    case = cases.get_case(session, case_id)
    if case.expediente_id is not None:
        return Owner("expediente", case.expediente_id)
    if case.project_id is not None:
        return Owner("project", case.project_id)
    raise RuntimeError(f"case {case_id} has no owner, which seia_case.one_owner forbids")


@dataclass(frozen=True, slots=True)
class ParseState:
    """How far docparse got with a file (HIF-104): a ``parse_run`` status, or ``not_queued``."""

    status: str
    page_count: int | None  # known once a run finished


NOT_QUEUED = ParseState("not_queued", None)


@dataclass(frozen=True, slots=True)
class Listed:
    upload: Upload
    parse: ParseState


def list_for_case(session: Session, case_id: int) -> list[Listed]:
    """The case's uploads, newest first, each with its parse state; ``cases.CaseNotFoundError`` for no such case."""
    repo = CaseUploadRepository(session)
    uploads = repo.for_case(_owner(session, case_id), case_id)
    runs = repo.latest_parses([u.file.blob_id for u in uploads if u.file.blob_id is not None])
    return [Listed(u, _parse_state(runs.get(u.file.blob_id or 0))) for u in uploads]


def _parse_state(run: ParseRun | None) -> ParseState:
    return NOT_QUEUED if run is None else ParseState(run.status, run.page_count)


def upload(
    db: DatabaseService, store: ObjectStore, case_id: int, received: Received, *, name: str, kind: DocumentKind
) -> Upload:
    """Store the PDF and record it on the case. The same file sent again to the same case returns the
    first upload (marked as the Adenda if it now is one); the same file on another case is its own
    document, sharing the one blob."""
    with db.transaction() as session:
        owner = _owner(session, case_id)  # an unknown case stores nothing
        # Content-addressed, so a rollback below leaves at most an orphan object, never a wrong one.
        stored, _ = store.put_if_absent(
            blob_key(received.sha256), received.file, size=received.size, sha256=received.sha256, content_type=PDF
        )
        uploads = CaseUploadRepository(session)
        if (earlier := uploads.find(owner, case_id, received.sha256)) is not None:
            return _promote(earlier, kind)
        try:
            with session.begin_nested():
                return _record(session, owner, case_id, received, stored, name=name, kind=kind)
        except IntegrityError:
            # A concurrent request for the same file and case recorded it first: return that one.
            if (earlier := uploads.find(owner, case_id, received.sha256)) is not None:
                return _promote(earlier, kind)
            raise


def _promote(upload: Upload, kind: DocumentKind) -> Upload:
    """A file first uploaded as 'other' and then filed as the Adenda is the Adenda."""
    if kind == "adenda" and upload.document.attributes.get("kind") != "adenda":
        upload.document.attributes["kind"] = "adenda"
    return upload


def _record(
    session: Session,
    owner: Owner,
    case_id: int,
    received: Received,
    stored: StoredObject,
    *,
    name: str,
    kind: DocumentKind,
) -> Upload:
    uploads = CaseUploadRepository(session)
    blob = BlobRepository(session).upsert(
        Blob(
            sha256=received.sha256,
            key=stored.key,
            bytes=stored.bytes,
            content_type=PDF,
            etag=stored.etag,
            version_id=stored.version_id,
        )
    )
    ref = upload_ref(case_id, received.sha256)
    document = uploads.add(
        Document(
            expediente_id=owner.id if owner.kind == "expediente" else None,
            project_id=owner.id if owner.kind == "project" else None,
            source_ref=ref,
            generated_at=datetime.now(UTC),
            attributes={"origin": "platform-upload", "kind": kind, "case_id": case_id},
        )
    )
    file = uploads.add_file(
        DocumentFile(
            document_id=document.id,
            storage=STORAGE,
            # (storage, path) is unique, and one blob may be filed on many cases: the path names this
            # upload; the bytes are at the blob's key (blob_id).
            path=ref,
            sha256=received.sha256,
            bytes=stored.bytes,
            media_type=PDF,
            blob_id=blob.id,
            original_name=unicodedata.normalize("NFC", name),
        )
    )
    return Upload(document, file)
