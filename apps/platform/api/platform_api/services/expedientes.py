"""One expediente as the ficha shows it (HIF-51): the e-SEIA listing data the importer wrote,
plus the extracted document pack when the expediente was mined. Nothing is invented here: an
expediente without a committed artifact simply has no pack, and the ficha says so.
"""

from dataclasses import dataclass

from sqlalchemy.orm import Session

from hif_db.repositories import Located, ProjectGroupQueries
from hif_similares.expediente import Expediente, ExpedienteNotAvailableError, load_expediente


class ExpedienteNotFoundError(LookupError):
    """No expediente carries the seia id; the API maps it to 404."""


@dataclass(frozen=True)
class ExpedienteFicha:
    located: Located
    """The extracted document pack; ``None`` while the expediente has not been mined."""
    pack: Expediente | None


def ficha(session: Session, seia_id: int) -> ExpedienteFicha:
    """The expediente's ficha data: never synthesized, only read."""
    located = ProjectGroupQueries(session).locate(seia_id)
    if located is None:
        raise ExpedienteNotFoundError(f"no expediente {seia_id}")
    try:
        pack = load_expediente(str(seia_id))
    except ExpedienteNotAvailableError:
        pack = None
    return ExpedienteFicha(located, pack)
