"""HTTP routes. Thin: parse, call a service, map errors. No queries here."""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from hif_db.health import database_ok
from hif_db.session import get_session
from platform_api.api.schemas import Health, ItemCreate, ItemOut
from platform_api.services import items

router = APIRouter()
SessionDep = Annotated[Session, Depends(get_session)]


@router.get("/health", operation_id="getHealth", responses={503: {"description": "The database is unreachable"}})
def health(session: SessionDep) -> Health:
    if not database_ok(session):
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail="database unreachable")
    return Health(status="ok", database="ok")


@router.get("/items", operation_id="listItems")
def list_items(session: SessionDep, limit: Annotated[int, Query(ge=1, le=100)] = 20) -> list[ItemOut]:
    return [ItemOut.model_validate(i) for i in items.list_items(session, limit)]


@router.post("/items", status_code=status.HTTP_201_CREATED, operation_id="createItem")
def create_item(payload: ItemCreate, session: SessionDep) -> ItemOut:
    try:
        item = items.create_item(session, payload.name)
    except items.InvalidItemError as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(exc)) from exc
    return ItemOut.model_validate(item)
