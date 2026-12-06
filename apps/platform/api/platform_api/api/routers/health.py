"""Liveness and database reachability."""

from fastapi import APIRouter, HTTPException, status

from hif_db.health import database_ok
from platform_api.api.deps import SessionDep
from platform_api.api.schemas import Health

router = APIRouter()


@router.get("/health", operation_id="getHealth", responses={503: {"description": "The database is unreachable"}})
def health(session: SessionDep) -> Health:
    if not database_ok(session):
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail="database unreachable")
    return Health(status="ok", database="ok")
