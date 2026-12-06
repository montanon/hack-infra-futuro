"""Notification routes for the signed-in user (HIF-117). Each reads or changes only the caller's rows."""

from datetime import datetime
from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response, status
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict

from hif_db.service import DatabaseService, get_db
from platform_api.api.auth import CallerDep
from platform_api.services.auth import Caller
from platform_api.services.notifications import inbox

router = APIRouter(tags=["notifications"])
DbDep = Annotated[DatabaseService, Depends(get_db)]

_AUTH: dict[int | str, dict[str, Any]] = {
    401: {"description": "No valid token"},
    403: {"description": "The account is deactivated"},
}
_NOT_FOUND: dict[int | str, dict[str, Any]] = {**_AUTH, 404: {"description": "Not found for this user"}}


def inactive_to_403(_request: Request, exc: Exception) -> JSONResponse:
    """A deactivated account gets 403 from every route here."""
    return JSONResponse(status_code=status.HTTP_403_FORBIDDEN, content={"detail": str(exc)})


class ProfileOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    email: str | None
    display_name: str | None
    email_opt_out: bool


class NotificationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    case_id: int
    kind: str
    title: str
    body: str
    action_url: str
    created_at: datetime
    read_at: datetime | None


class UnreadCountOut(BaseModel):
    unread: int


class ReadAllOut(BaseModel):
    marked: int


class FollowOut(BaseModel):
    following: bool


class NotificationSettingsIn(BaseModel):
    email_opt_out: bool


@router.put("/me/profile", operation_id="syncMyProfile", responses=_AUTH)
def sync_profile(db: DbDep, caller: CallerDep) -> ProfileOut:
    """Create or refresh the caller's profile from their verified identity. The web app calls it
    after sign-in; every other route here does the same on its own."""
    with db.transaction() as session:
        return ProfileOut.model_validate(inbox.sync_user(session, caller))


@router.patch("/me/notification-settings", operation_id="updateMyNotificationSettings", responses=_AUTH)
def update_settings(payload: NotificationSettingsIn, db: DbDep, caller: CallerDep) -> ProfileOut:
    with db.transaction() as session:
        return ProfileOut.model_validate(inbox.set_email_opt_out(session, caller, opt_out=payload.email_opt_out))


@router.get("/notifications", operation_id="listMyNotifications", responses=_AUTH)
def list_notifications(
    db: DbDep,
    caller: CallerDep,
    unread: bool = False,
    before: Annotated[int | None, Query(description="The last id seen, for the next page")] = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
) -> list[NotificationOut]:
    with db.transaction() as session:  # the first call creates the caller's profile
        rows = inbox.notices(session, caller, unread=unread, before_id=before, limit=limit)
        return [NotificationOut.model_validate(n) for n in rows]


@router.get("/notifications/unread-count", operation_id="countMyUnreadNotifications", responses=_AUTH)
def unread_count(db: DbDep, caller: CallerDep) -> UnreadCountOut:
    with db.transaction() as session:
        return UnreadCountOut(unread=inbox.unread_count(session, caller))


@router.post("/notifications/read-all", operation_id="markAllMyNotificationsRead", responses=_AUTH)
def read_all(db: DbDep, caller: CallerDep) -> ReadAllOut:
    with db.transaction() as session:
        return ReadAllOut(marked=inbox.mark_all_read(session, caller))


@router.post(
    "/notifications/{notice_id}/read",
    operation_id="markMyNotificationRead",
    status_code=status.HTTP_204_NO_CONTENT,
    responses=_NOT_FOUND,
)
def read_one(notice_id: int, db: DbDep, caller: CallerDep) -> Response:
    try:
        with db.transaction() as session:
            inbox.mark_read(session, caller, notice_id)
    except inbox.NotFoundError as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, str(exc)) from exc
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/cases/{case_id}/follow", operation_id="getCaseFollow", responses=_NOT_FOUND)
def get_follow(case_id: int, db: DbDep, caller: CallerDep) -> FollowOut:
    try:
        with db.transaction() as session:
            return FollowOut(following=inbox.is_following(session, caller, case_id))
    except inbox.NotFoundError as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, str(exc)) from exc


@router.put(
    "/cases/{case_id}/follow", operation_id="followCase", status_code=status.HTTP_204_NO_CONTENT, responses=_NOT_FOUND
)
def follow_case(case_id: int, db: DbDep, caller: CallerDep) -> Response:
    return _follow(db, caller, case_id, on=True)


@router.delete(
    "/cases/{case_id}/follow", operation_id="unfollowCase", status_code=status.HTTP_204_NO_CONTENT, responses=_NOT_FOUND
)
def unfollow_case(case_id: int, db: DbDep, caller: CallerDep) -> Response:
    return _follow(db, caller, case_id, on=False)


def _follow(db: DatabaseService, caller: Caller, case_id: int, *, on: bool) -> Response:
    try:
        with db.transaction() as session:
            inbox.follow(session, caller, case_id, on=on)
    except inbox.NotFoundError as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, str(exc)) from exc
    return Response(status_code=status.HTTP_204_NO_CONTENT)
