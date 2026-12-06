"""Participation routes (HIF-140): a case's participation windows, and filing a citizen observation.

Thin: parse, call ``services.participation``, map errors. Reads are public (project data is public,
ADR-0024); filing an observation needs a signed-in caller (ADR-0029). The observation keeps only a keyed
hash of who filed it, never the subject, for the filer's standing (HIF-214).
"""

from datetime import UTC, date, datetime
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, Path, status
from pydantic import BaseModel, ConfigDict, Field

from platform_api.api.auth import CallerDep
from platform_api.api.deps import UNAUTHENTICATED, CaseId, DbDep, ReadDep
from platform_api.services import cases, participation

router = APIRouter(tags=["participation"])
ProcessId = Annotated[int, Path(ge=1, le=2**63 - 1)]


def utc_now() -> datetime:
    """The request's clock; tests override this dependency to pin the date."""
    return datetime.now(UTC)


NowDep = Annotated[datetime, Depends(utc_now)]


class ParticipationWindowOut(BaseModel):
    id: int
    kind: str = Field(description="pac, pac_new_round, pcpi, pcpi_new_round or indigenous_meetings.")
    round: int | None
    opens_on: date | None
    closes_on: date | None
    status: Literal["open", "upcoming", "closed", "unscheduled"] = Field(
        description="Against today's date in Chile; closes_on is the last day an observation is taken."
    )
    observations: int = Field(description="Observations filed in this window, on e-SEIA or here.")
    closed_by_sea: bool = Field(
        description="Closed by the SEA's step on the case (close_pac, close_pcpi...) before closes_on had passed."
    )


class CaseParticipationOut(BaseModel):
    case_id: int
    project_id: int | None
    project_name: str | None
    expediente_name: str | None
    windows: list[ParticipationWindowOut] = Field(description="Earliest opening first; unscheduled last.")


class ObservationIn(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    text: str = Field(min_length=10, max_length=5000)
    idempotency_key: str = Field(min_length=1, max_length=100, pattern=r"^[A-Za-z0-9_-]+$")


class ParticipationObservationOut(BaseModel):
    id: int
    participation_process_id: int
    submitted_at: datetime


@router.get(
    "/cases/{case_id}/participation",
    operation_id="getCaseParticipation",
    responses={404: {"description": "No such case"}},
)
def get_case_participation(case_id: CaseId, session: ReadDep, now: NowDep) -> CaseParticipationOut:
    """The case's project and its participation windows, each open, upcoming, closed or unscheduled."""
    try:
        found = participation.for_case(session, case_id, now.astimezone(participation.CHILE).date())
    except cases.CaseNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    return CaseParticipationOut(
        case_id=found.case_id,
        project_id=found.project_id,
        project_name=found.project_name,
        expediente_name=found.expediente_name,
        windows=[
            ParticipationWindowOut(
                id=w.process.id,
                kind=w.process.kind,
                round=w.process.round,
                opens_on=w.process.opens_on,
                closes_on=w.process.closes_on,
                status=w.status,
                observations=w.observations,
                closed_by_sea=w.closed_by_sea,
            )
            for w in found.windows
        ],
    )


@router.post(
    "/cases/{case_id}/participation/{process_id}/observations",
    operation_id="submitObservation",
    status_code=status.HTTP_201_CREATED,
    responses={
        **UNAUTHENTICATED,
        404: {"description": "No such case, or the window is not the case's"},
        409: {"description": "The window is not open or not a PAC round, or the key filed another observation"},
    },
)
def submit_observation(
    case_id: CaseId, process_id: ProcessId, payload: ObservationIn, db: DbDep, now: NowDep, *, caller: CallerDep
) -> ParticipationObservationOut:
    """File an observation in an open window. A retry with the same key returns the first one."""
    try:
        with db.transaction() as session:
            filed = participation.submit(
                session,
                case_id,
                process_id,
                text=payload.text,
                idempotency_key=payload.idempotency_key,
                now=now,
                filer_sub=caller.sub,
            )
            observation = filed.observation
            return ParticipationObservationOut(
                id=observation.id,
                participation_process_id=observation.participation_process_id,
                submitted_at=observation.submitted_at or now,
            )
    except (cases.CaseNotFoundError, participation.ProcessNotFoundError) as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except (
        participation.WindowNotOpenError,
        participation.NotCitizenWindowError,
        participation.ObservationKeyReusedError,
    ) as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc
