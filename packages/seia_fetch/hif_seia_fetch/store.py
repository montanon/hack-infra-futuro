"""Write a parsed index into the DB as the expediente's proceeding and documents (idempotent).

A document is keyed like the seed importer's: ``evaluacion/<row no>`` within the expediente, so a
re-run finds every row and inserts nothing. Senders and recipients are not stored: the index names
natural persons, and the ficha does not need them.
"""

from collections.abc import Sequence
from typing import Any, Final

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session
from sqlmodel import col

from hif_db.models import (
    INDEX_PROCEEDING_REF,
    Document,
    DocumentFile,
    DocumentType,
    Expediente,
    Proceeding,
    ProceedingDocument,
)
from hif_db.repositories import ExpedienteFetchRepository
from hif_seia_fetch.index import IndexRow

PART: Final = "evaluacion"
SEIA_URL: Final = "seia-url"
PROCEEDING_REF: Final = INDEX_PROCEEDING_REF
PROCEEDING_KIND: Final = "revision"  # the closest existing kind; a dedicated one needs a migration (see handoff)
_DOCUMENT_PAGE = "documento.php"


def expediente_id(session: Session, seia_id: int) -> int | None:
    return session.scalar(select(col(Expediente.id)).where(col(Expediente.seia_id) == seia_id))


def _proceeding(session: Session, expediente: int) -> Proceeding:
    found = session.scalars(
        select(Proceeding).where(
            col(Proceeding.expediente_id) == expediente,
            col(Proceeding.kind) == PROCEEDING_KIND,
            col(Proceeding.source_ref) == PROCEEDING_REF,
        )
    ).one_or_none()
    if found is None:
        found = Proceeding(expediente_id=expediente, kind=PROCEEDING_KIND, source_ref=PROCEEDING_REF)
        session.add(found)
        session.flush()
    return found


def store_rows(session: Session, fetch_id: int, seia_id: int, expediente: int, rows: Sequence[IndexRow]) -> int:
    """Save each row (committing after each) and count it done; returns how many were new."""
    fetches = ExpedienteFetchRepository(session)
    proceeding = _proceeding(session, expediente)
    types = dict(session.execute(select(col(DocumentType.name), col(DocumentType.id))).all())
    inserted = 0
    for row in rows:
        source_ref = f"{PART}/{row.row_no}"
        exists = session.scalar(
            select(Document).where(col(Document.expediente_id) == expediente, col(Document.source_ref) == source_ref)
        )
        if exists is not None and exists.generated_at is None and row.generated_at is not None:
            # A re-run completes a date an earlier run could not read (HIF-230).
            exists.generated_at = row.generated_at
        if exists is None:
            attributes: dict[str, Any] = {}
            if row.url and _DOCUMENT_PAGE in row.url:
                attributes["url"] = row.url
            document = Document(
                expediente_id=expediente,
                source_ref=source_ref,
                index_seia_id=seia_id,
                part=PART,
                row_no=row.row_no,
                folio=row.folio,
                official_number=row.official_number,
                document_type_id=types.get(row.doc_type),
                generated_at=row.generated_at,
                seia_document_id=row.seia_document_id,
                attributes=attributes,
            )
            session.add(document)
            session.flush()
            session.add(ProceedingDocument(proceeding_id=proceeding.id, document_id=document.id, role="index"))
            if row.url and _DOCUMENT_PAGE not in row.url:
                # The e-SEIA links one resolution PDF from several expedientes: the first keeps the file row.
                session.execute(
                    insert(DocumentFile)
                    .values(document_id=document.id, storage=SEIA_URL, path=row.url)
                    .on_conflict_do_nothing(index_elements=["storage", "path"])
                )
            inserted += 1
        fetches.increment_done(fetch_id)
        session.commit()
    return inserted
