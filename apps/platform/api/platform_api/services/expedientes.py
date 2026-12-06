"""One expediente as the ficha shows it (HIF-51): the e-SEIA listing data the importer wrote,
plus the extracted document pack when the expediente was mined. Nothing is invented here: an
expediente without a committed artifact simply has no pack, and the ficha says so.
"""

from dataclasses import dataclass
from datetime import date

from sqlalchemy.orm import Session

from hif_db.repositories import Located, ProjectGroupQueries
from hif_db.repositories.documents import DocumentRepository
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


def _records(session: Session, expediente_id: int) -> list[Record]:
    found = DocumentRepository(session).proceeding_records(expediente_id)
    records = [
        Record(p.filed_on, p.kind, p.outcome_stated or p.legal_source or p.source_ref, None) for p in found.proceedings
    ]
    for row in found.documents:
        doc = row.document
        when = doc.generated_at.date() if doc.generated_at else None
        kind = row.type_name or "Documento"
        records.append(Record(when, kind, doc.official_number or doc.folio or kind, row.url))
    return sorted(records, key=lambda r: (r.date is None, r.date or date.min))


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
