"""Simulations: start one from any step of a real expediente's history (``services/simulations``)."""

from fastapi import APIRouter, HTTPException, status
from fastapi.responses import JSONResponse

from platform_api.api.auth import CallerDep
from platform_api.api.deps import UNAUTHENTICATED, DbDep
from platform_api.api.routers.participation import NowDep
from platform_api.api.schemas import SimulationIn, SimulationOut, SimulationRejectedOut
from platform_api.services import auth, participation, simulations
from platform_api.services.seia_fsm_gen import State

router = APIRouter()


@router.post(
    "/simulations",
    operation_id="startSimulation",
    status_code=status.HTTP_201_CREATED,
    response_model=SimulationOut,  # the 409 body is SimulationRejectedOut, returned as a JSONResponse
    responses={
        **UNAUTHENTICATED,
        403: {"description": "Only an evaluador (or a dev session) may start a simulation"},
        404: {"description": "No such real expediente (replay case)"},
        409: {"model": SimulationRejectedOut, "description": "The kernel refuses one of the replay's steps"},
        422: {"description": "The step is not in the replay's history"},
    },
)
def start_simulation(payload: SimulationIn, db: DbDep, caller: CallerDep, now: NowDep) -> SimulationOut | JSONResponse:
    """Open a new simulation at the real expediente's state after step ``upto_seq``, by taking its steps up
    to that one through the kernel. The real expediente does not change. A retry with the same
    ``idempotency_key`` returns the simulation the first request opened. All or nothing: a step the kernel
    refuses opens nothing (409, with the step, the reason and its legal source)."""
    if not auth.may_act_as(caller, "sea"):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Solo quien evalúa (grupo «evaluador») puede reproducir un expediente real desde un paso.",
        )
    today = now.astimezone(participation.CHILE).date()
    try:
        with db.transaction() as session:
            made = simulations.fork(
                session, payload.replay_case_id, payload.upto_seq, today=today, idempotency_key=payload.idempotency_key
            )
            return SimulationOut(
                id=made.case.id,
                state=State(made.case.state),
                replay_case_id=made.replay_case_id,
                upto_seq=made.upto_seq,
            )
    except simulations.ReplayNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except simulations.StepOutOfRangeError as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(exc)) from exc
    except simulations.ForkRefusedError as exc:
        body = SimulationRejectedOut(step=exc.seq, reason=exc.reason, legal_source=exc.legal_source)
        return JSONResponse(status_code=status.HTTP_409_CONFLICT, content=body.model_dump())
