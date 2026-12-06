"""Documents a titular uploads to a case through the platform (HIF-142).

An upload is a ``document`` owned by the case's expediente (or project), with ``source_ref``
``upload/case-<id>/<sha256>`` so the same file sent twice to one case is one row, and one
``document_file`` in the object store that points at its ``blob``. Rows copied from e-SEIA are never
touched here.
"""

from dataclasses import dataclass
from typing import Literal

from sqlalchemy import ColumnElement, select
from sqlalchemy.dialects.postgresql import distinct_on
from sqlmodel import col

from hif_db.models import Document, DocumentFile, ParseRun
from hif_db.repository import BaseRepository

UPLOAD_PREFIX = "upload/case-"


def upload_ref(case_id: int, sha256: str) -> str:
    return f"{UPLOAD_PREFIX}{case_id}/{sha256}"


@dataclass(frozen=True, slots=True)
class Owner:
    """What owns a case's documents: its expediente, or its project when it has none (``one_owner``)."""

    kind: Literal["expediente", "project"]
    id: int


@dataclass(frozen=True, slots=True)
class Upload:
    document: Document
    file: DocumentFile


class CaseUploadRepository(BaseRepository[Document]):
    model = Document
    natural_key = ("expediente_id", "project_id", "source_ref")

    def find(self, owner: Owner, case_id: int, sha256: str) -> Upload | None:
        rows = self._uploads(owner, col(Document.source_ref) == upload_ref(case_id, sha256))
        return rows[0] if rows else None

    def for_case(self, owner: Owner, case_id: int) -> list[Upload]:
        """The case's uploads, newest first."""
        return self._uploads(owner, col(Document.source_ref).startswith(f"{UPLOAD_PREFIX}{case_id}/", autoescape=True))

    def latest_parses(self, blob_ids: list[int]) -> dict[int, ParseRun]:
        """Each blob's parse run to show: the current one, else the newest; a blob never queued is absent."""
        if not blob_ids:
            return {}
        runs = self.session.scalars(
            select(ParseRun)
            .where(col(ParseRun.blob_id).in_(blob_ids))
            .order_by(col(ParseRun.blob_id), col(ParseRun.is_current).desc(), col(ParseRun.id).desc())
            .ext(distinct_on(col(ParseRun.blob_id)))
        )
        return {run.blob_id: run for run in runs}

    def add_file(self, file: DocumentFile) -> DocumentFile:
        """Stage the file of a document already added, and flush it."""
        self.session.add(file)
        self.session.flush()
        return file

    def _uploads(self, owner: Owner, which: ColumnElement[bool]) -> list[Upload]:
        stmt = select(Document, DocumentFile).join(DocumentFile, col(DocumentFile.document_id) == col(Document.id))
        match owner.kind:
            case "expediente":
                stmt = stmt.where(col(Document.expediente_id) == owner.id)
            case "project":
                stmt = stmt.where(col(Document.project_id) == owner.id)
        stmt = stmt.where(which)
        rows = self.session.execute(stmt.order_by(col(Document.generated_at).desc(), col(Document.id).desc())).all()
        return [Upload(document, file) for document, file in rows]
