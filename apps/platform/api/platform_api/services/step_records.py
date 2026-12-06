"""The records a kernel step stands for, created in the step's transaction (HIF-217).

On a case the platform runs (live or simulation), opening a participation window opens its
``participation_process`` row, and issuing an ICSARA records it. Without them a case that was never
seeded could not be observed by a vecino nor answered by the titular. A replay is the SEIA's record:
its windows and ICSARAs come from its documents, never from here.

Terms, from the corpus (``seia/participation.md``), in días hábiles from the step's day:

- PAC: 60 on an EIA (Ley 19.300 art. 29; RSEIA art. 90), 20 on a DIA (Ley 19.300 art. 30 bis;
  RSEIA art. 94).
- New round after a substantive Adenda: 30 on an EIA (RSEIA art. 92), 10 on a DIA (RSEIA art. 96).
- PCPI: no fixed term (RSEIA art. 85); it stays open until the SEA closes it.

A window is closed by the case's history (``case_facts.participation_closed``), not here.
"""

from datetime import UTC, date, datetime

from sqlalchemy import func, select
from sqlalchemy.orm import Session
from sqlmodel import col

from hif_db.models import CaseEvent, Document, Icsara, ParticipationProcess, SeiaCase
from platform_api.services import seia_fsm_gen as fsm

PLATFORM_MODES = frozenset({"live", "simulation"})

# (kind, días hábiles on an EIA, on a DIA); None: no fixed term.
_WINDOWS: dict[fsm.Event, tuple[str, int | None, int | None]] = {
    fsm.Event.OPEN_PAC: ("pac", 60, 20),
    fsm.Event.OPEN_PCPI: ("pcpi", None, None),
    fsm.Event.OPEN_NEW_PARTICIPATION_ROUND: ("pac_new_round", 30, 10),
}
_NUMBERED = frozenset({"pac_new_round"})  # one row per round; the others are one per expediente

_ICSARA_KINDS = ("icsara", "complementario")  # then "additional" (RSEIA arts. 38, 41, 43)


def on_step(session: Session, case: SeiaCase, event: fsm.Event, facts: frozenset[str], day: date) -> None:
    """Create what ``event`` stands for on ``case``, as of ``day``; nothing for a replay, for a case
    with no expediente, or for a step that stands for no record."""
    if case.mode not in PLATFORM_MODES or case.expediente_id is None:
        return
    if event in _WINDOWS:
        _open_window(session, case.expediente_id, _WINDOWS[event], is_eia="is_eia" in facts, day=day)
    elif event is fsm.Event.ISSUE_ICSARA:
        _record_icsara(session, case, case.expediente_id, day=day)


def _open_window(
    session: Session, expediente_id: int, window: tuple[str, int | None, int | None], *, is_eia: bool, day: date
) -> None:
    kind, eia_days, dia_days = window
    rows = list(
        session.scalars(
            select(ParticipationProcess).where(
                col(ParticipationProcess.expediente_id) == expediente_id, col(ParticipationProcess.kind) == kind
            )
        )
    )
    if kind not in _NUMBERED and rows:
        return  # already on record (a seeded or imported window): kept as it is
    days = eia_days if is_eia else dia_days
    session.add(
        ParticipationProcess(
            expediente_id=expediente_id,
            kind=kind,
            round=len(rows) + 1 if kind in _NUMBERED else None,
            opens_on=day,
            closes_on=fsm.add_dias_habiles(day, days) if days is not None else None,
        )
    )
    session.flush()


def _record_icsara(session: Session, case: SeiaCase, expediente_id: int, *, day: date) -> None:
    """The case's n-th ``issue_icsara`` step issues ICSARA n; one already on record (a simulation seeded
    with the real ICSARA and its observations) is the one it issues, kept as it is."""
    sequence = session.scalar(
        select(func.count()).where(
            col(CaseEvent.case_id) == case.id,
            col(CaseEvent.kind) == "step",
            col(CaseEvent.event) == fsm.Event.ISSUE_ICSARA.value,
        )
    )
    if sequence is None or sequence < 1:
        return
    on_record = session.scalar(
        select(func.count()).where(col(Icsara.expediente_id) == expediente_id, col(Icsara.sequence) == sequence)
    )
    if on_record:
        return
    document = Document(
        expediente_id=expediente_id,
        source_ref=f"platform/case/{case.id}/icsara/{sequence}",
        generated_at=datetime.now(UTC),
        attributes={"origin": "platform", "kind": "icsara", "case_id": case.id, "issued_on": day.isoformat()},
    )
    session.add(document)
    session.flush()
    kind = _ICSARA_KINDS[sequence - 1] if sequence <= len(_ICSARA_KINDS) else "additional"
    session.add(Icsara(expediente_id=expediente_id, document_id=document.id, sequence=sequence, kind=kind))
    session.flush()
