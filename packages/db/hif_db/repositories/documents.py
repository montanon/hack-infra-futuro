"""Repositories for documents, their parties and their files (design §5.6), and the two reads the
platform needs: an expediente's document index in order, and one document with its files."""

from dataclasses import dataclass
from typing import ClassVar

from sqlalchemy import func, select
from sqlmodel import col

from hif_db.models import Document, DocumentFile, DocumentRecipient, DocumentType, Party, Proceeding, ProceedingDocument
from hif_db.repository import BaseRepository


@dataclass(frozen=True)
class DocumentWithFiles:
    document: Document
    files: list[DocumentFile]  # by locator, then path; empty when the row has no file


@dataclass(frozen=True)
class ProceedingDocumentRow:
    proceeding_id: int
    document: Document
    type_name: str | None
    url: str | None  # the e-SEIA file URL of the document's first ``seia-url`` file, when the row has one


@dataclass(frozen=True)
class ExpedienteDocumentRow:
    expediente_id: int
    document: Document
    type_name: str | None
    url: str | None  # as in ``ProceedingDocumentRow``


@dataclass(frozen=True)
class ProceedingRecords:
    proceedings: list[Proceeding]  # by filing date, undated last
    documents: list[ProceedingDocumentRow]


class DocumentTypeRepository(BaseRepository[DocumentType]):
    model = DocumentType
    natural_key: ClassVar[tuple[str, ...]] = ("slug",)


class PartyRepository(BaseRepository[Party]):
    model = Party
    natural_key: ClassVar[tuple[str, ...]] = (
        "expediente_id",
        "project_id",
        "role",
        "organization_id",
        "appearance_ref",
    )


class DocumentRepository(BaseRepository[Document]):
    model = Document
    natural_key: ClassVar[tuple[str, ...]] = ("expediente_id", "project_id", "source_ref")

    def index(self, expediente_id: int) -> list[Document]:
        """The expediente's document index as e-SEIA lists it: by part, by the index a row is listed in,
        then by row; ``id`` breaks the ties of rows a source left unnumbered."""
        return list(
            self.session.scalars(
                select(Document)
                .where(col(Document.expediente_id) == expediente_id)
                .order_by(
                    col(Document.part).nulls_last(),
                    col(Document.index_seia_id).nulls_last(),
                    col(Document.row_no).nulls_last(),
                    col(Document.id),
                )
            )
        )

    def proceeding_records(self, expediente_id: int) -> ProceedingRecords:
        """An expediente's proceedings and the documents they hold, in two queries."""
        proceedings = list(
            self.session.scalars(
                select(Proceeding)
                .where(col(Proceeding.expediente_id) == expediente_id)
                .order_by(col(Proceeding.filed_on).nulls_last(), col(Proceeding.id))
            )
        )
        if not proceedings:
            return ProceedingRecords([], [])
        first_url = (
            select(func.min(DocumentFile.path))
            .where(col(DocumentFile.document_id) == col(Document.id), col(DocumentFile.storage) == "seia-url")
            .correlate(Document)
            .scalar_subquery()
        )
        rows = self.session.execute(
            select(col(ProceedingDocument.proceeding_id), Document, col(DocumentType.name), first_url)
            .join(Document, col(Document.id) == col(ProceedingDocument.document_id))
            .outerjoin(DocumentType, col(DocumentType.id) == col(Document.document_type_id))
            .where(col(ProceedingDocument.proceeding_id).in_([p.id for p in proceedings]))
            .order_by(col(Document.generated_at).nulls_last(), col(Document.id))
        )
        return ProceedingRecords(proceedings, [ProceedingDocumentRow(r[0], r[1], r[2], r[3]) for r in rows])

    def for_expedientes(self, expediente_ids: list[int]) -> dict[int, list[ExpedienteDocumentRow]]:
        """The stored documents of many expedientes in one query, grouped by expediente (no N+1)."""
        if not expediente_ids:
            return {}
        first_url = (
            select(func.min(DocumentFile.path))
            .where(col(DocumentFile.document_id) == col(Document.id), col(DocumentFile.storage) == "seia-url")
            .correlate(Document)
            .scalar_subquery()
        )
        grouped: dict[int, list[ExpedienteDocumentRow]] = {}
        rows = self.session.execute(
            select(Document, col(DocumentType.name), first_url)
            .outerjoin(DocumentType, col(DocumentType.id) == col(Document.document_type_id))
            .where(col(Document.expediente_id).in_(expediente_ids))
            .order_by(col(Document.generated_at).nulls_last(), col(Document.id))
        )
        for document, type_name, url in rows:
            if document.expediente_id is not None:
                grouped.setdefault(document.expediente_id, []).append(
                    ExpedienteDocumentRow(document.expediente_id, document, type_name, url)
                )
        return grouped

    def with_files(self, document_id: int) -> DocumentWithFiles:
        """The document and its files; ``LookupError`` when no document has the id."""
        document = self.session.get(Document, document_id)
        if document is None:
            raise LookupError(f"no document {document_id}")
        files = self.session.scalars(
            select(DocumentFile)
            .where(col(DocumentFile.document_id) == document_id)
            .order_by(col(DocumentFile.locator).nulls_last(), col(DocumentFile.path))
        )
        return DocumentWithFiles(document, list(files))


class DocumentRecipientRepository(BaseRepository[DocumentRecipient]):
    model = DocumentRecipient
    natural_key: ClassVar[tuple[str, ...]] = ("document_id", "party_id")


class DocumentFileRepository(BaseRepository[DocumentFile]):
    model = DocumentFile
    natural_key: ClassVar[tuple[str, ...]] = ("storage", "path")
