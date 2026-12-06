"""Citizen participation on a case: its windows (PAC, PCPI rounds) and filing an observation (HIF-140).

A window's status is read from its dates against today's date in Chile: ``open`` from its opening day
to its closing day inclusive, ``upcoming`` before, ``closed`` after, ``unscheduled`` when no opening day
is known. An open window is ``closed`` once the SEA closed its kind of participation: the case's history
holds ``close_pac`` (for PAC windows) or ``close_pcpi`` (for PCPI windows) dated on or after the window
opened (HIF-168). The close is read from the recorded steps, not from a stored fact: ``participation_closed``
is a derived guard (data-model.md), and a later round opened after the close is open again. An
observation is accepted only while its window is open. A retry with the same idempotency
key returns the first observation; the same key with other text is a conflict. The service only
flushes: the caller owns the transaction.
"""

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date, datetime
from typing import Literal
from zoneinfo import ZoneInfo

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from hif_db.models import ParticipationProcess
from hif_db.repositories.participation import FiledObservation, ParticipationRepository
from platform_api.services import cases
from platform_api.services import seia_fsm_gen as fsm

CHILE = ZoneInfo("America/Santiago")
UNIQUE_VIOLATION = "23505"
# The kernel step that closes each kind of window. Indigenous meetings have no close step.
CLOSED_BY = {
    "pac": fsm.Event.CLOSE_PAC,
    "pac_new_round": fsm.Event.CLOSE_PAC,
    "pcpi": fsm.Event.CLOSE_PCPI,
    "pcpi_new_round": fsm.Event.CLOSE_PCPI,
}

WindowStatus = Literal["open", "upcoming", "closed", "unscheduled"]


class ProcessNotFoundError(LookupError):
    """No participation window with this id belongs to the case; the API maps it to 404."""


class WindowNotOpenError(ValueError):
    """The window is not open today; the API maps it to 409."""


class ObservationKeyReusedError(ValueError):
    """The key already filed a different observation; the API maps it to 409."""


@dataclass(frozen=True)
class WindowView:
    process: ParticipationProcess
    status: WindowStatus
    observations: int


@dataclass(frozen=True)
class CaseParticipation:
    case_id: int
    project_id: int | None
    project_name: str | None
    expediente_name: str | None
    windows: Sequence[WindowView]


def today_in_chile() -> date:
    return datetime.now(CHILE).date()


def status_on(process: ParticipationProcess, today: date, closes: Sequence[date] = ()) -> WindowStatus:
    """``closes``: the days the SEA closed this kind of participation on the case."""
    if process.opens_on is None:
        return "unscheduled"
    if today < process.opens_on:
        return "upcoming"
    if process.closes_on is not None and today > process.closes_on:
        return "closed"
    if _closed_by_sea(process, closes):
        return "closed"
    return "open"


def _closed_by_sea(process: ParticipationProcess, closes: Sequence[date]) -> bool:
    return process.opens_on is not None and any(day >= process.opens_on for day in closes)


def sea_closes(session: Session, case_id: int) -> dict[fsm.Event, list[date]]:
    """The days, in Chile, the case's history closed participation, per closing event."""
    found: dict[fsm.Event, list[date]] = {}
    for step in cases.history(session, case_id):
        if step.kind == "step" and step.event in (fsm.Event.CLOSE_PAC.value, fsm.Event.CLOSE_PCPI.value):
            when = step.occurred_at or step.recorded_at
            found.setdefault(fsm.Event(step.event), []).append(when.astimezone(CHILE).date())
    return found


def _closes_of(process: ParticipationProcess, closes: dict[fsm.Event, list[date]]) -> list[date]:
    event = CLOSED_BY.get(process.kind)
    return closes.get(event, []) if event is not None else []


def for_case(session: Session, case_id: int, today: date) -> CaseParticipation:
    """The case's project and its participation windows; a simulation has no expediente, so none."""
    case = cases.get_case(session, case_id)
    if case.expediente_id is None:
        return CaseParticipation(case.id, None, None, None, [])
    repo = ParticipationRepository(session)
    found = repo.expediente_with_project(case.expediente_id)
    expediente, project = found if found is not None else (None, None)
    closes = sea_closes(session, case.id)
    windows = [
        WindowView(
            process=w.process,
            status=status_on(w.process, today, _closes_of(w.process, closes)),
            observations=w.observations,
        )
        for w in repo.windows(case.expediente_id)
    ]
    return CaseParticipation(
        case_id=case.id,
        project_id=project.id if project is not None else None,
        project_name=project.name if project is not None else None,
        expediente_name=expediente.name if expediente is not None else None,
        windows=windows,
    )


def submit(
    session: Session,
    case_id: int,
    process_id: int,
    *,
    text: str,
    idempotency_key: str,
    now: datetime,
) -> FiledObservation:
    case = cases.get_case(session, case_id)
    repo = ParticipationRepository(session)
    process = repo.process(process_id)
    if process is None or case.expediente_id is None or process.expediente_id != case.expediente_id:
        raise ProcessNotFoundError(f"case {case_id} has no participation window {process_id}")
    earlier = repo.by_key(process.expediente_id, idempotency_key)
    if earlier is not None:
        return _same_or_conflict(earlier, process, text)
    closes = _closes_of(process, sea_closes(session, case.id))
    status = status_on(process, now.astimezone(CHILE).date(), closes)
    if status != "open":
        raise WindowNotOpenError(_not_open_reason(process, status, closed_by_sea=_closed_by_sea(process, closes)))
    try:
        # A savepoint: a concurrent retry with the same key that commits first makes this insert hit
        # the document's unique key; only the savepoint rolls back and the first observation answers.
        with session.begin_nested():
            return repo.add_observation(process, text=text, idempotency_key=idempotency_key, submitted_at=now)
    except IntegrityError as exc:
        if getattr(exc.orig, "sqlstate", None) != UNIQUE_VIOLATION:
            raise
        first = repo.by_key(process.expediente_id, idempotency_key)
        if first is None:
            raise
        return _same_or_conflict(first, process, text)


def _same_or_conflict(earlier: FiledObservation, process: ParticipationProcess, text: str) -> FiledObservation:
    if earlier.text != text or earlier.observation.participation_process_id != process.id:
        raise ObservationKeyReusedError("this idempotency key already filed another observation")
    return earlier


def _not_open_reason(process: ParticipationProcess, status: WindowStatus, *, closed_by_sea: bool) -> str:
    if closed_by_sea and status == "closed":
        return "the SEA closed this participation on the case"
    if status == "upcoming":
        return f"the window opens on {process.opens_on}"
    if status == "closed":
        return f"the window closed on {process.closes_on}"
    return "the window has no opening date yet"
