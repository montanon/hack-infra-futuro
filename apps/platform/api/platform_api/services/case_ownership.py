"""Case ownership checks for titular callers (HIF-259).

A signed-in titular may mutate (or read private Adenda drafts of) a case only when the case belongs
to an organisation they actively belong to — either through ``expediente.titular_id`` or an
explicit ``case_assignment`` in role ``titular``. The dev caller (local work and demos) bypasses
ownership checks just as ``auth.may_act_as`` does.
"""

from sqlalchemy import select
from sqlalchemy.orm import Session
from sqlmodel import col

from hif_db.models import AppUser, CaseAssignment, Expediente, OrganizationMember
from platform_api.services import cases
from platform_api.services.auth import Caller


class NotCaseOwnerError(PermissionError):
    """The caller does not belong to the case's titular organisation; the API maps it to 403."""


def titular_organization_ids(session: Session, case_id: int) -> set[int]:
    """The organisation ids that hold the ``titular`` role on ``case_id`` (raises ``CaseNotFoundError``)."""
    case = cases.get_case(session, case_id)
    org_ids: set[int] = set()
    if case.expediente_id is not None:
        expediente = session.get(Expediente, case.expediente_id)
        if expediente is not None and expediente.titular_id is not None:
            org_ids.add(expediente.titular_id)
    assigned = select(col(CaseAssignment.organization_id)).where(
        col(CaseAssignment.case_id) == case_id,
        col(CaseAssignment.role) == "titular",
    )
    org_ids.update(session.scalars(assigned))
    return org_ids


def caller_organization_ids(session: Session, cognito_sub: str) -> set[int]:
    """The organisation ids an active user belongs to (empty when unknown, inactive, or unaffiliated)."""
    stmt = (
        select(col(OrganizationMember.organization_id))
        .join(AppUser, col(AppUser.id) == col(OrganizationMember.user_id))
        .where(col(AppUser.cognito_sub) == cognito_sub, col(AppUser.active))
    )
    return set(session.scalars(stmt))


def require_titular_owner(session: Session, case_id: int, caller: Caller) -> None:
    """Verify ``caller`` belongs to the case's titular organisation.

    Raises ``cases.CaseNotFoundError`` when the case does not exist, and ``NotCaseOwnerError`` when
    a signed-in caller does not belong to the case's titular organisation (fail-closed when the case
    has no titular organisation or the caller has no active membership).
    """
    case_orgs = titular_organization_ids(session, case_id)
    if caller.mode == "dev":
        return
    if not case_orgs or not (case_orgs & caller_organization_ids(session, caller.sub)):
        raise NotCaseOwnerError("Este caso no pertenece a tu organización.")
