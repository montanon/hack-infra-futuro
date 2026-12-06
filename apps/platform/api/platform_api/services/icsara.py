"""The ICSARAs of a case and their observations, read-only (HIF-142, shared with HIF-141)."""

from sqlalchemy.orm import Session

from hif_db.repositories.icsara_reads import IcsaraReads, IcsaraWithObservations
from platform_api.services import cases


def for_case(session: Session, case_id: int) -> list[IcsaraWithObservations]:
    """Newest first; empty when there is none yet. ``cases.CaseNotFoundError`` for no such case.

    A simulation runs on its own platform expediente: it reads the ICSARAs of its project's real (SEIA)
    expedientes (the Kimal demo answers the real round's observations), plus the rounds the simulation
    issued that the record lacks (HIF-217). Never another simulation's.
    """
    case = cases.get_case(session, case_id)
    reads = IcsaraReads(session)
    own = reads.for_expediente(case.expediente_id) if case.expediente_id is not None else []
    if case.mode != "simulation":
        return own
    project_id = case.project_id
    if project_id is None and case.expediente_id is not None:
        project_id = reads.project_of(case.expediente_id)
    real = reads.for_project(project_id, real_only=True) if project_id is not None else []
    issued = {r.icsara.sequence for r in real}
    merged = real + [r for r in own if r.icsara.sequence not in issued]
    return sorted(merged, key=lambda r: (r.icsara.sequence, r.icsara.id), reverse=True)
