"""The records a kernel step stands for, created in the step's transaction (HIF-217).

On a case the platform runs (live or simulation), opening a participation window opens its
``participation_process`` row (an EIA's PAC on admission, when the kernel counts it open), and
issuing an ICSARA records it. Without them a case that was never seeded could not be observed by a
vecino nor answered by the titular. A replay is the SEIA's record: its windows and ICSARAs come from
its documents, never from here.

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
from sqlalchemy.sql.elements import ColumnElement
from sqlmodel import col

from hif_db.models import CaseEvent, Document, Expediente, Icsara, ParticipationProcess, SeiaCase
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
        _open_window(session, case, case.expediente_id, event, is_eia="is_eia" in facts, day=day)
    elif event is fsm.Event.ADMIT and "is_eia" in facts:
        # An EIA's PAC runs from admission (Ley 19.300 art. 29), as the kernel derives it: no open_pac step.
        _open_window(session, case, case.expediente_id, fsm.Event.OPEN_PAC, is_eia=True, day=day)
    elif event is fsm.Event.ISSUE_ICSARA:
        _record_icsara(session, case, case.expediente_id, day=day)


def _steps_taken(session: Session, case: SeiaCase, event: fsm.Event) -> int:
    """How many ``event`` steps the case has, this one included: the number of the record it stands for."""
    taken = session.scalar(
        select(func.count()).where(
            col(CaseEvent.case_id) == case.id, col(CaseEvent.kind) == "step", col(CaseEvent.event) == event.value
        )
    )
    return taken or 0


def _open_window(
    session: Session, case: SeiaCase, expediente_id: int, event: fsm.Event, *, is_eia: bool, day: date
) -> None:
    """A window already on record (seeded or imported) is the one the step opens, kept as it is: the only
    one of a ``pac`` or ``pcpi``; the round with the step's number for a new round."""
    kind, eia_days, dia_days = _WINDOWS[event]
    number = _steps_taken(session, case, event) if kind in _NUMBERED else None
    on_record_query = select(func.count()).where(
        col(ParticipationProcess.expediente_id) == expediente_id, col(ParticipationProcess.kind) == kind
    )
    if number is not None:  # a pac or pcpi on record counts whatever round a seed gave it
        on_record_query = on_record_query.where(col(ParticipationProcess.round) == number)
    on_record = session.scalar(on_record_query)
    if on_record:
        return
    days = eia_days if is_eia else dia_days
    session.add(
        ParticipationProcess(
            expediente_id=expediente_id, kind=kind, round=number, opens_on=day, closes_on=_closing_day(day, days)
        )
    )
    session.flush()


def _closing_day(day: date, days: int | None) -> date | None:
    """The term's last día hábil; None for no fixed term, or past the kernel's holiday calendar, where the
    day is unknown (the window still opens; the SEA closes it with a step)."""
    if days is None:
        return None
    try:
        return fsm.add_dias_habiles(day, days)
    except fsm.CalendarRangeError:
        return None


def _record_icsara(session: Session, case: SeiaCase, expediente_id: int, *, day: date) -> None:
    """The case's n-th ``issue_icsara`` step issues ICSARA n; one already on record is the one it issues,
    kept as it is. A simulation reads its project's real ICSARAs (``icsara.for_case``: the Kimal demo
    answers the real round's gold), so for it the real (SEIA) expedientes' ICSARA n counts as on record too, never another simulation's."""
    sequence = _steps_taken(session, case, fsm.Event.ISSUE_ICSARA)
    if sequence < 1:
        return
    scope: ColumnElement[bool]
    if case.mode == "simulation":
        project = select(col(Expediente.project_id)).where(col(Expediente.id) == expediente_id).scalar_subquery()
        real = select(col(Expediente.id)).where(col(Expediente.project_id) == project, col(Expediente.origin) == "seia")
        scope = (col(Icsara.expediente_id) == expediente_id) | col(Icsara.expediente_id).in_(real)
    else:
        scope = col(Icsara.expediente_id) == expediente_id
    on_record = session.scalar(select(func.count()).where(scope, col(Icsara.sequence) == sequence))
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
