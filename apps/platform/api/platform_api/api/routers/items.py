"""The template's items, kept as the smallest example of a route."""

from typing import Annotated

from fastapi import APIRouter, HTTPException, Query, status

from platform_api.api.auth import CallerDep
from platform_api.api.deps import UNAUTHENTICATED, SessionDep
from platform_api.api.schemas import ItemCreate, ItemOut
from platform_api.services import items

router = APIRouter()


@router.get("/items", operation_id="listItems")
def list_items(session: SessionDep, limit: Annotated[int, Query(ge=1, le=100)] = 20) -> list[ItemOut]:
    return [ItemOut.model_validate(i) for i in items.list_items(session, limit)]


@router.post("/items", status_code=status.HTTP_201_CREATED, operation_id="createItem", responses=UNAUTHENTICATED)
def create_item(payload: ItemCreate, session: SessionDep, _caller: CallerDep) -> ItemOut:
    try:
        item = items.create_item(session, payload.name)
    except items.InvalidItemError as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(exc)) from exc
    return ItemOut.model_validate(item)
