"""The signed-in user's side of notifications (HIF-117): their profile, inbox, follows and settings.

Every call first syncs the caller's ``app_user`` row from the authenticated ``Caller``, whose email
Cognito has verified (ADR-0029). So a user is in the system, and can be told about cases, from their
first authenticated request; no separate ID-token round trip is needed.
"""

from sqlalchemy.orm import Session

from hif_db.models import AppUser, Notification, SeiaCase
from hif_db.repositories import AppUserRepository, CaseFollowerRepository, NotificationRepository
from platform_api.services.auth import Caller


class NotFoundError(LookupError):
    """No such row for this caller; the API maps it to 404."""


class InactiveUserError(PermissionError):
    """The caller's account was deactivated; the API maps it to 403."""


def sync_user(session: Session, caller: Caller) -> AppUser:
    """The caller's row, created or refreshed. The Cognito username is often the ``sub`` or a federated
    id, not a person's name, so it is never stored as ``display_name``: the stored name is kept."""
    user = AppUserRepository(session).sync_profile(caller.sub, email=caller.email, display_name=None)
    if not user.active:
        raise InactiveUserError("this account is deactivated")
    return user


def notices(session: Session, caller: Caller, *, unread: bool, before_id: int | None, limit: int) -> list[Notification]:
    user = sync_user(session, caller)
    return NotificationRepository(session).for_user(user.id, limit=limit, before_id=before_id, unread=unread)


def unread_count(session: Session, caller: Caller) -> int:
    return NotificationRepository(session).unread_count(sync_user(session, caller).id)


def mark_read(session: Session, caller: Caller, notice_id: int) -> None:
    if not NotificationRepository(session).mark_read(sync_user(session, caller).id, notice_id):
        raise NotFoundError(f"no notice {notice_id}")


def mark_all_read(session: Session, caller: Caller) -> int:
    return NotificationRepository(session).mark_all_read(sync_user(session, caller).id)


def follow(session: Session, caller: Caller, case_id: int, *, on: bool) -> None:
    if session.get(SeiaCase, case_id) is None:
        raise NotFoundError(f"no case {case_id}")
    user = sync_user(session, caller)
    followers = CaseFollowerRepository(session)
    if on:
        followers.follow(case_id, user.id)
    else:
        followers.unfollow(case_id, user.id)


def is_following(session: Session, caller: Caller, case_id: int) -> bool:
    if session.get(SeiaCase, case_id) is None:
        raise NotFoundError(f"no case {case_id}")
    user = sync_user(session, caller)
    return CaseFollowerRepository(session).get_by_key(case_id=case_id, user_id=user.id) is not None


def set_email_opt_out(session: Session, caller: Caller, *, opt_out: bool) -> AppUser:
    user = sync_user(session, caller)
    user.email_opt_out = opt_out
    session.flush()
    return user
