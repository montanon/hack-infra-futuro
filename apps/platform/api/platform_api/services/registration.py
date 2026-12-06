"""Register a project on the platform (HIF-40): a live case at the kernel's start, IDEA.

From there the titular moves it only through kernel steps (``assess_listed``, then ``file_dia`` or
``file_eia``), and the DIA or EIA itself is uploaded to the case (``case_documents``). Nothing here sets a
state or a fact: ``is_dia``/``is_eia`` come from the filing step.
"""

from sqlalchemy.orm import Session

from hif_db.repositories.registration import Registered, Registrations
from platform_api.services import cases

MODE = "live"


def register(session: Session, *, name: str, instrument: str, idempotency_key: str, caller_sub: str) -> Registered:
    """The registration made with ``idempotency_key``, made now if there is none. The expediente's titular is
    the organisation the caller acts for, when they act for exactly one; otherwise it stays unset."""
    repo = Registrations(session)
    if (found := repo.find(idempotency_key)) is not None:
        return found
    added = repo.add(idempotency_key, name=name, instrument=instrument, titular_id=repo.sole_organization(caller_sub))
    if added is None:  # a concurrent request with the same key made it first
        if (raced := repo.find(idempotency_key)) is None:
            raise RuntimeError(f"registration {idempotency_key!r} conflicted but cannot be read")
        return raced
    project, expediente = added
    case = cases.open_case(session, mode=MODE, expediente_id=expediente.id)  # the kernel's start, IDEA
    return Registered(project, expediente, case)
