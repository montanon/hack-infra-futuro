"""SEIA cases: read one, and take a kernel step on it (ADR-0018)."""

from datetime import datetime
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session

from platform_api.api.auth import CallerDep
from platform_api.api.deps import UNAUTHENTICATED, CaseId, DbDep, ReadDep
from platform_api.api.routers.participation import utc_now
from platform_api.api.schemas import (
    CaseEventIn,
    CaseEventOut,
    CaseOut,
    CaseProjectOut,
    CaseSummaryOut,
    EnabledEventOut,
    StepRejectedOut,
)
from platform_api.services import auth, case_ownership, cases, participation
from platform_api.services.seia_fsm_gen import Actor, State

router = APIRouter()
"""A replay case is the SEIA's record, the one simulations fork from: no step is taken on it by request."""


def _case_out(session: Session, case_id: int, actor: Actor | None) -> CaseOut:
    case = cases.get_case(session, case_id)
    state = State(case.state)
    history = cases.history(session, case_id)
    # Stored facts plus those derived for a step taken now (HIF-168, HIF-162).
    known = cases.guard_facts(history, case.facts, on=cases.legal_day(None))
    # A real expediente (replay) is read-only: it offers no step (a step on it is refused, 409).
    read_only = case.mode == cases.READ_ONLY_MODE
    enabled = cases.offered_events(state, actor, known, history) if actor is not None and not read_only else []
    return CaseOut(
        id=case.id,
        state=state,
        mode=case.mode,
        version=case.version,
        facts=sorted(known),
        kernel_sha256=case.kernel_sha256,
        history=[CaseEventOut.model_validate(e) for e in history],
        enabled=[EnabledEventOut.model_validate(e) for e in enabled],
    )


def _conflict(reason: str, legal_source: str | None = None) -> JSONResponse:
    body = StepRejectedOut(reason=reason, legal_source=legal_source)
    return JSONResponse(status_code=status.HTTP_409_CONFLICT, content=body.model_dump())


@router.get("/cases", operation_id="listCases")
def list_cases(
    session: ReadDep,
    *,
    actor: Actor | None = None,
    limit: Annotated[int, Query(ge=1, le=cases.MAX_PAGE)] = 50,
    seia_id: Annotated[int | None, Query(ge=1, le=2**63 - 1)] = None,
    project_id: Annotated[int | None, Query(ge=1, le=2**63 - 1)] = None,
    mode: Literal["replay", "live", "simulation"] | None = None,
    now: Annotated[datetime, Depends(utc_now)],
) -> list[CaseSummaryOut]:
    """Cases newest step first. With ``actor``, only the cases where that actor has a kernel rule
    from the current state (what waits on that role now); ``seia_id``, ``project_id`` and ``mode``
    narrow to one expediente's cases, one project's (its simulations included) and one kind of run. Open one with ``GET /cases/{id}?actor=`` for its
    history and enabled events."""
    today = now.astimezone(participation.CHILE).date()
    rows = cases.list_cases(session, actor=actor, limit=limit, seia_id=seia_id, project_id=project_id, mode=mode)
    deadlines = participation.next_deadlines(session, [row.case for row in rows], today)
    forks = cases.forked(session, (row.case.id for row in rows))
    return [
        CaseSummaryOut(
            id=row.case.id,
            state=State(row.case.state),
            mode=row.case.mode,
            version=row.case.version,
            project=CaseProjectOut(id=row.project_id, name=row.project_name),
            seia_id=row.seia_id,
            last_step_at=row.case.state_since,
            imported=cases.is_imported(row),
            forked=row.case.id in forks,
            next_deadline=None if deadline is None else deadline.on,
            business_days_left=None if deadline is None else deadline.business_days_left,
        )
        for row, deadline in zip(rows, deadlines, strict=True)
    ]


@router.get("/cases/{case_id}", operation_id="getCase", responses={404: {"description": "No such case"}})
def get_case(case_id: CaseId, session: ReadDep, actor: Actor | None = None) -> CaseOut:
    """The case's state, its history, and the events ``actor`` may fire now (for the role switcher)."""
    try:
        return _case_out(session, case_id, actor)
    except cases.CaseNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc


def _not_your_role(actor: Actor) -> str:
    groups = auth.groups_for(actor)
    ask = (
        f" Pide a quien administra Territoria que te agregue al grupo «{'» o «'.join(groups)}»."
        if groups
        else " Ningún rol de Territoria actúa por este actor."
    )
    return f"Con tu rol no puedes actuar como «{actor}» en este caso.{ask}"


@router.post(
    "/cases/{case_id}/events",
    operation_id="applyCaseEvent",
    response_model=CaseOut,  # the 409 body is StepRejectedOut, returned as a JSONResponse
    responses={
        **UNAUTHENTICATED,
        403: {"description": "The caller's role group may not act as this actor"},
        404: {"description": "No such case"},
        409: {
            "model": StepRejectedOut,
            "description": "The kernel rejects the step, the case changed, the key was used for another step, or the case is a "
            "real expediente (replay), which is read-only",
        },
    },
)
def apply_case_event(case_id: CaseId, payload: CaseEventIn, db: DbDep, caller: CallerDep) -> CaseOut | JSONResponse:
    """Take one kernel step on the case; a retry with the same idempotency key returns the first
    outcome. A system-only actor (the clock) fails validation (422). The actor must be one the caller's
    role group allows (403 otherwise; judge review J-08)."""
    if not auth.may_act_as(caller, payload.actor):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=_not_your_role(payload.actor),
        )
    try:
        with db.transaction() as session:
            if payload.actor is Actor.TITULAR:
                case_ownership.require_titular_owner(session, case_id, caller)
            if cases.get_case(session, case_id).mode == cases.READ_ONLY_MODE:
                return _conflict(cases.READ_ONLY)
            cases.apply_event(
                session,
                case_id,
                payload.event,
                payload.actor,
                idempotency_key=payload.idempotency_key,
                declares=payload.declarations,
                triggered_by=caller.sub,
            )
            return _case_out(session, case_id, payload.actor)
    except case_ownership.NotCaseOwnerError as exc:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(exc)) from exc
    except cases.CaseNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except cases.DeclarationNotAllowedError as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(exc)) from exc
    except cases.StepRejectedError as exc:
        return _conflict(exc.rejection.reason, exc.rejection.legal_source)
    except (cases.StaleCaseError, cases.IdempotencyKeyReusedError) as exc:
        return _conflict(str(exc))
