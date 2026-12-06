"""Citizen participation on a case: its windows (PAC, PCPI rounds) and filing an observation (HIF-140).

A window's status is read from its dates against today's date in Chile: ``open`` from its opening day
to its closing day inclusive, ``upcoming`` before, ``closed`` after, ``unscheduled`` when no opening day
is known. An open window is ``closed`` once the SEA closed its kind of participation on the case: the
case's history closes that window (``cases.participation_closed``, the kernel's own derivation) with a
step on or after the window opened (HIF-168). A later round, opened after the close, is open again.
An observation is accepted only while its window is open. A retry with the same idempotency
key returns the first observation; the same key with other text is a conflict. The service only
flushes: the caller owns the transaction.
"""

import logging
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from datetime import date, datetime, time
from typing import Literal
from zoneinfo import ZoneInfo

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from hif_db.models import CaseEvent, ParticipationProcess, SeiaCase
from hif_db.repositories.participation import FiledObservation, ParticipationRepository
from platform_api.services import cases, standing
from platform_api.services import seia_fsm_gen as fsm
from platform_api.settings import ObserverKeyNotConfiguredError

log = logging.getLogger(__name__)

CHILE = ZoneInfo("America/Santiago")
UNIQUE_VIOLATION = "23505"
# The rounds where anyone may file an observation (corpus: seia/participation.md); a PCPI is a consultation
# with indigenous groups through their institutions, not an open call.
CITIZEN_KINDS = frozenset({"pac", "pac_new_round"})
# The kernel window each kind of process is; a new round of either kind is the kernel's new round.
# indigenous_meetings is deliberately unmapped: the kernel has no window for it, and it takes no observations.
WINDOW_OF = {
    "pac": cases.Window.PAC,
    "pcpi": cases.Window.PCPI,
    "pac_new_round": cases.Window.NEW_ROUND,
    "pcpi_new_round": cases.Window.NEW_ROUND,
}

WindowStatus = Literal["open", "upcoming", "closed", "unscheduled"]


class ProcessNotFoundError(LookupError):
    """No participation window with this id belongs to the case; the API maps it to 404."""


class WindowNotOpenError(ValueError):
    """The window is not open today; the API maps it to 409."""


class NotCitizenWindowError(ValueError):
    """The window is an indigenous consultation or meeting round, not a PAC; the API maps it to 409."""


class ObservationKeyReusedError(ValueError):
    """The key already filed a different observation; the API maps it to 409."""


@dataclass(frozen=True)
class WindowView:
    process: ParticipationProcess
    status: WindowStatus
    observations: int
    closed_by_sea: bool = False  # closed by the case's steps, not by reaching closes_on


@dataclass(frozen=True)
class CaseParticipation:
    case_id: int
    project_id: int | None
    project_name: str | None
    expediente_name: str | None
    windows: Sequence[WindowView]


def today_in_chile() -> date:
    return datetime.now(CHILE).date()


def status_on(process: ParticipationProcess, today: date, *, closed_by_sea: bool = False) -> WindowStatus:
    """``closed_by_sea``: the case's history closed this window since it opened (``closed_by_sea``)."""
    if process.opens_on is None:
        return "unscheduled"
    if today < process.opens_on:
        return "upcoming"
    if (process.closes_on is not None and today > process.closes_on) or closed_by_sea:
        return "closed"
    return "open"


def closed_by_sea(process: ParticipationProcess, history: Sequence[CaseEvent], facts: Iterable[str]) -> bool:
    """The case's steps closed this window on or after its opening day, in Chile."""
    window = WINDOW_OF.get(process.kind)
    if window is None or process.opens_on is None:
        return False
    # A process has a day, not a time: a close earlier on the day a later round opens also counts (rare).
    opened = datetime.combine(process.opens_on, time.min, tzinfo=CHILE)
    return cases.participation_closed(history, facts, window, opened)


def _view(process: ParticipationProcess, observations: int, today: date, *, closed: bool) -> WindowView:
    status = status_on(process, today, closed_by_sea=closed)
    early = closed and status == "closed" and (process.closes_on is None or today <= process.closes_on)
    return WindowView(process=process, status=status, observations=observations, closed_by_sea=early)


# The cases a deadline is shown for: run on the platform. A replay or an imported case is the SEIA's record.
DEADLINE_MODES = frozenset({"live", "simulation"})


@dataclass(frozen=True)
class Deadline:
    on: date
    business_days_left: int | None  # días hábiles after today up to ``on``; None outside the kernel's calendar


def next_deadlines(session: Session, rows: Sequence[SeiaCase], today: date) -> list[Deadline | None]:
    """Each case's earliest last day of its open participation windows (a window the SEA closed is not open),
    and the días hábiles left until it, from the kernel's calendar (ADR-0031). None for a replay case, a case
    with no expediente, or no open window with a closing day. One windows query and at most one history query
    for the whole list, whatever its length."""
    eligible = [(c, c.expediente_id) for c in rows if c.mode in DEADLINE_MODES and c.expediente_id is not None]
    processes = ParticipationRepository(session).processes_of({expediente_id for _, expediente_id in eligible})
    # Open by their dates first: histories are read only for cases where some window could still be open.
    dated: dict[int, tuple[SeiaCase, list[ParticipationProcess]]] = {}
    for case, expediente_id in eligible:
        found = [
            p for p in processes.get(expediente_id, []) if p.closes_on is not None and status_on(p, today) == "open"
        ]
        if found:
            dated[case.id] = (case, found)
    histories = cases.histories(session, list(dated))
    deadlines = {
        case_id: _deadline(found, histories.get(case_id, []), case.facts, today)
        for case_id, (case, found) in dated.items()
    }
    return [deadlines.get(c.id) for c in rows]


def _deadline(
    dated: Sequence[ParticipationProcess], history: Sequence[CaseEvent], facts: Iterable[str], today: date
) -> Deadline | None:
    days = [p.closes_on for p in dated if p.closes_on is not None and not closed_by_sea(p, history, facts)]
    if not days:
        return None
    on = min(days)
    try:
        left: int | None = fsm.dias_habiles_between(today, on)
    except fsm.CalendarRangeError:
        left = None
    return Deadline(on=on, business_days_left=left)


def for_case(session: Session, case_id: int, today: date) -> CaseParticipation:
    """The case's project and its participation windows. A case owned by a project alone (a simulation
    with no expediente) has no windows: they belong to an expediente."""
    case = cases.get_case(session, case_id)
    repo = ParticipationRepository(session)
    if case.expediente_id is None:
        owner = repo.project(case.project_id) if case.project_id is not None else None
        return CaseParticipation(case.id, case.project_id, owner.name if owner is not None else None, None, [])
    found = repo.expediente_with_project(case.expediente_id)
    expediente, project = found if found is not None else (None, None)
    history = cases.history(session, case.id)
    windows = [
        _view(w.process, w.observations, today, closed=closed_by_sea(w.process, history, case.facts))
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
    filer_sub: str,
) -> FiledObservation:
    """File ``text`` in the window. The observation keeps a keyed hash of ``filer_sub``, never the subject,
    so the filer's standing can be read later (HIF-214); with no key configured it keeps none."""
    case = cases.get_case(session, case_id)
    repo = ParticipationRepository(session)
    process = repo.process(process_id)
    if process is None or case.expediente_id is None or process.expediente_id != case.expediente_id:
        raise ProcessNotFoundError(f"case {case_id} has no participation window {process_id}")
    earlier = repo.by_key(process.expediente_id, idempotency_key)
    if earlier is not None:
        return _same_or_conflict(earlier, process, text)
    if process.kind not in CITIZEN_KINDS:
        raise NotCitizenWindowError("Esta consulta es con pueblos indígenas: no recibe observaciones del público")
    # Share-lock the case before reading whether the SEA closed the PAC: a close_pac (its compare-and-set
    # updates the row) cannot commit between this check and the insert below.
    case = cases.lock_case(session, case_id)
    closed = closed_by_sea(process, cases.history(session, case.id), case.facts)
    status = status_on(process, now.astimezone(CHILE).date(), closed_by_sea=closed)
    if status != "open":
        raise WindowNotOpenError(_not_open_reason(process, status, closed_by_sea=closed))
    try:
        # A savepoint: a concurrent retry with the same key that commits first makes this insert hit
        # the document's unique key; only the savepoint rolls back and the first observation answers.
        with session.begin_nested():
            return repo.add_observation(
                process, text=text, idempotency_key=idempotency_key, submitted_at=now, filer_key=_filer_key(filer_sub)
            )
    except IntegrityError as exc:
        if getattr(exc.orig, "sqlstate", None) != UNIQUE_VIOLATION:
            raise
        first = repo.by_key(process.expediente_id, idempotency_key)
        if first is None:
            raise
        return _same_or_conflict(first, process, text)


def _filer_key(sub: str) -> str | None:
    try:
        return standing.filer_key(sub)
    except ObserverKeyNotConfiguredError:
        log.warning("no observer key: the observation is filed without a filer key")
        return None


def _same_or_conflict(earlier: FiledObservation, process: ParticipationProcess, text: str) -> FiledObservation:
    if earlier.text != text or earlier.observation.participation_process_id != process.id:
        raise ObservationKeyReusedError("this idempotency key already filed another observation")
    return earlier


def _not_open_reason(process: ParticipationProcess, status: WindowStatus, *, closed_by_sea: bool) -> str:
    if closed_by_sea and status == "closed":
        return "El SEA cerró la participación ciudadana de este caso"
    if status == "upcoming" and process.opens_on is not None:
        return f"El plazo de participación ciudadana abre el {_spanish_day(process.opens_on)}"
    if status == "closed" and process.closes_on is not None:
        return f"El plazo de participación ciudadana cerró el {_spanish_day(process.closes_on)}"
    return "El plazo de participación ciudadana aún no tiene fecha de apertura"


MONTHS = (
    "enero",
    "febrero",
    "marzo",
    "abril",
    "mayo",
    "junio",
    "julio",
    "agosto",
    "septiembre",
    "octubre",
    "noviembre",
    "diciembre",
)


def _spanish_day(day: date) -> str:
    """A date as people read it in Chile: 5 de marzo de 2026."""
    return f"{day.day} de {MONTHS[day.month - 1]} de {day.year}"
