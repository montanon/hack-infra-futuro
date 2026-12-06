"""SEIA cases: read one, and take a kernel step on it (ADR-0018)."""

from fastapi import APIRouter, HTTPException, status
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session

from platform_api.api.auth import CallerDep
from platform_api.api.deps import UNAUTHENTICATED, DbDep, ReadDep
from platform_api.api.schemas import (
    CaseEventIn,
    CaseEventOut,
    CaseOut,
    EnabledEventOut,
    StepRejectedOut,
)
from platform_api.services import cases
from platform_api.services.seia_fsm_gen import Actor, State

router = APIRouter()


def _case_out(session: Session, case_id: int, actor: Actor | None) -> CaseOut:
    case = cases.get_case(session, case_id)
    state = State(case.state)
    enabled = cases.enabled_events(state, actor, case.facts) if actor is not None else []
    return CaseOut(
        id=case.id,
        state=state,
        version=case.version,
        facts=case.facts,
        kernel_sha256=case.kernel_sha256,
        history=[CaseEventOut.model_validate(e) for e in cases.history(session, case_id)],
        enabled=[EnabledEventOut.model_validate(e) for e in enabled],
    )


def _conflict(reason: str, legal_source: str | None = None) -> JSONResponse:
    body = StepRejectedOut(reason=reason, legal_source=legal_source)
    return JSONResponse(status_code=status.HTTP_409_CONFLICT, content=body.model_dump())


@router.get("/cases/{case_id}", operation_id="getCase", responses={404: {"description": "No such case"}})
def get_case(case_id: int, session: ReadDep, actor: Actor | None = None) -> CaseOut:
    """The case's state, its history, and the events ``actor`` may fire now (for the role switcher)."""
    try:
        return _case_out(session, case_id, actor)
    except cases.CaseNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc


@router.post(
    "/cases/{case_id}/events",
    operation_id="applyCaseEvent",
    response_model=CaseOut,  # the 409 body is StepRejectedOut, returned as a JSONResponse
    responses={
        **UNAUTHENTICATED,
        404: {"description": "No such case"},
        409: {
            "model": StepRejectedOut,
            "description": "The kernel rejects the step, the case changed, or the key was used for another step",
        },
    },
)
def apply_case_event(case_id: int, payload: CaseEventIn, db: DbDep, caller: CallerDep) -> CaseOut | JSONResponse:
    """Take one kernel step on the case; a retry with the same idempotency key returns the first
    outcome. A system-only actor (the clock) fails validation (422)."""
    try:
        with db.transaction() as session:
            cases.apply_event(
                session,
                case_id,
                payload.event,
                payload.actor,
                idempotency_key=payload.idempotency_key,
                facts=payload.facts,
                triggered_by=caller.sub,
            )
            return _case_out(session, case_id, payload.actor)
    except cases.CaseNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except cases.StepRejectedError as exc:
        return _conflict(exc.rejection.reason, exc.rejection.legal_source)
    except (cases.StaleCaseError, cases.IdempotencyKeyReusedError) as exc:
        return _conflict(str(exc))
