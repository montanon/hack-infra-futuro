"""The ICSARAs of a case and their observations, read-only (HIF-142, shared with HIF-141)."""

from sqlalchemy.orm import Session

from hif_db.repositories.icsara_reads import IcsaraReads, IcsaraWithObservations
from platform_api.services import cases


def for_case(session: Session, case_id: int) -> list[IcsaraWithObservations]:
    """Newest first; empty when there is none yet. ``cases.CaseNotFoundError`` for no such case.

    A simulation runs on its own platform expediente, which has no ICSARA of its own: it reads the
    ICSARAs of its project's real expedientes (the Kimal demo answers the real round's observations).
    """
    case = cases.get_case(session, case_id)
    reads = IcsaraReads(session)
    own = reads.for_expediente(case.expediente_id) if case.expediente_id is not None else []
    if own or case.mode != "simulation":
        return own
    project_id = case.project_id
    if project_id is None and case.expediente_id is not None:
        project_id = reads.project_of(case.expediente_id)
    return reads.for_project(project_id) if project_id is not None else []
