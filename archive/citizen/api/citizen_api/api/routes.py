"""HTTP routes. Thin: parse, call a service, map errors. No queries here."""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from citizen_api.api.schemas import Health
from hif_db.health import database_ok
from hif_db.session import get_session

router = APIRouter()
SessionDep = Annotated[Session, Depends(get_session)]


@router.get("/health", operation_id="getHealth", responses={503: {"description": "The database is unreachable"}})
def health(session: SessionDep) -> Health:
    if not database_ok(session):
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail="database unreachable")
    return Health(status="ok", database="ok")
