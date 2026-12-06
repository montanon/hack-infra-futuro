"""Register a project on the platform (HIF-40): a live case at the kernel's start, IDEA.

From there the titular moves it only through kernel steps (``assess_listed``, then ``file_dia`` or
``file_eia``), and the DIA or EIA itself is uploaded to the case (``case_documents``). Nothing here sets a
state or a fact: ``is_dia``/``is_eia`` come from the filing step.
"""

import hashlib

from sqlalchemy.orm import Session

from hif_db.repositories.registration import Registered, Registrations
from platform_api.services import cases

MODE = "live"


def registration_key(caller_sub: str, idempotency_key: str) -> str:
    """The caller's key, hashed: another caller's same key is another registration, and the client's text
    never reaches ``project.key`` (public map data). 40 hex characters fit its 120 with the prefix."""
    return hashlib.sha256(f"{caller_sub}\0{idempotency_key}".encode()).hexdigest()[:40]


def register(session: Session, *, name: str, instrument: str, idempotency_key: str, caller_sub: str) -> Registered:
    """The registration the caller made with ``idempotency_key``, made now if there is none. The expediente's
    titular is the organisation the caller acts for, when they act for exactly one; otherwise it stays unset."""
    return register_with(
        Registrations(session), name=name, instrument=instrument, idempotency_key=idempotency_key, caller_sub=caller_sub
    )


def register_with(
    repo: Registrations, *, name: str, instrument: str, idempotency_key: str, caller_sub: str
) -> Registered:
    key = registration_key(caller_sub, idempotency_key)
    if (found := repo.find(key)) is not None:
        return found
    added = repo.add(key, name=name, instrument=instrument, titular_id=repo.sole_organization(caller_sub))
    if added is None:  # a concurrent request with the same key made it first
        if (raced := repo.find(key)) is None:
            raise RuntimeError(f"registration {key} conflicted but cannot be read")
        return raced
    project, expediente = added
    case = cases.open_case(repo.session, mode=MODE, expediente_id=expediente.id)  # the kernel's start, IDEA
    return Registered(project, expediente, case)
