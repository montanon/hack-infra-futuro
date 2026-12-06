"""Repositories for documents, their parties and their files (design §5.6), and the two reads the
platform needs: an expediente's document index in order, and one document with its files."""

from dataclasses import dataclass
from typing import ClassVar

from sqlalchemy import select
from sqlmodel import col

from hif_db.models import Document, DocumentFile, DocumentRecipient, DocumentType, Party
from hif_db.repository import BaseRepository


@dataclass(frozen=True)
class DocumentWithFiles:
    document: Document
    files: list[DocumentFile]  # by locator, then path; empty when the row has no file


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
