"""Repositories for users, their links to cases, and notices (ADR-0028).

A notice and its delivery are inserted only if missing: the fan-out in a retried step finds them
already there and changes nothing, so a step can never notify anyone twice.
"""

from collections.abc import Iterable
from typing import Any, ClassVar, NoReturn

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlmodel import SQLModel, col

from hif_db.models import (
    AppUser,
    CaseAssignment,
    CaseFollower,
    Notification,
    NotificationDelivery,
    OrganizationMember,
)
from hif_db.repository import BaseRepository


class AppUserRepository(BaseRepository[AppUser]):
    """Keyed by the Cognito subject, which never changes. A profile sync never touches ``active`` or
    ``email_opt_out``: only the user (or an admin) changes those."""

    model = AppUser
    natural_key: ClassVar[tuple[str, ...]] = ("cognito_sub",)
    insert_only: ClassVar[frozenset[str]] = BaseRepository.insert_only | {"active", "email_opt_out"}

    def sync_profile(self, cognito_sub: str, *, email: str | None, display_name: str | None) -> AppUser:
        """Create the user on first sign-in, or refresh the email and name from a verified ID token.
        A token without an email (or name) keeps the stored one instead of erasing it."""
        stored = self.get_by_key(cognito_sub=cognito_sub)
        if stored is not None:
            email = email if email is not None else stored.email
            display_name = display_name if display_name is not None else stored.display_name
        return self.upsert(AppUser(cognito_sub=cognito_sub, email=email, display_name=display_name))


class OrganizationMemberRepository(BaseRepository[OrganizationMember]):
    model = OrganizationMember
    natural_key: ClassVar[tuple[str, ...]] = ("user_id", "organization_id")


class CaseFollowerRepository(BaseRepository[CaseFollower]):
    model = CaseFollower
    natural_key: ClassVar[tuple[str, ...]] = ("case_id", "user_id")


class CaseAssignmentRepository(BaseRepository[CaseAssignment]):
    model = CaseAssignment
    natural_key: ClassVar[tuple[str, ...]] = ("case_id", "organization_id", "role")


class _WriteOnce[ModelT: SQLModel](BaseRepository[ModelT]):
    """Rows written once by the fan-out. ``upsert`` would reset read and delivery state (a sent email
    back to pending), so it is refused; ``add_once`` inserts if missing without expiring the session,
    which belongs to the caller's case step."""

    def upsert(self, _obj: ModelT) -> NoReturn:
        raise TypeError(f"{self.model.__name__} is written once: use add_once")

    def upsert_many(self, _objs: Iterable[ModelT]) -> NoReturn:
        raise TypeError(f"{self.model.__name__} is written once: use add_once")

    def _insert_if_missing(self, obj: ModelT) -> bool:
        values = self._values(obj)
        stmt = insert(self.table()).values(values).on_conflict_do_nothing(index_elements=list(self.natural_key))
        return bool(self.session.execute(stmt.returning(self._pk())).first())


class NotificationRepository(_WriteOnce[Notification]):
    """A notice, once written, is never rewritten by a later fan-out: only reading it changes it."""

    model = Notification
    natural_key: ClassVar[tuple[str, ...]] = ("user_id", "dedup_key")

    def add_once(self, notice: Notification) -> tuple[Notification, bool]:
        """Insert the notice unless the user already has one with its dedup key. Returns the stored
        notice and whether this call created it."""
        created = self._insert_if_missing(notice)
        return self.one_by_key(user_id=notice.user_id, dedup_key=notice.dedup_key), created

    def for_user(self, user_id: int, *, limit: int = 50, before_id: int | None = None) -> list[Notification]:
        """One page of the user's notices, newest first; pass the last id seen as ``before_id`` for the next."""
        if limit < 1:
            raise ValueError(f"limit must be at least 1, got {limit}")
        where: list[Any] = [col(Notification.user_id) == user_id]
        if before_id is not None:
            where.append(col(Notification.id) < before_id)
        stmt = select(Notification).where(*where).order_by(col(Notification.id).desc()).limit(limit)
        return list(self.session.scalars(stmt))


class NotificationDeliveryRepository(_WriteOnce[NotificationDelivery]):
    """The outbox. The fan-out adds rows; the delivery worker (HIF-115) claims and settles them."""

    model = NotificationDelivery
    natural_key: ClassVar[tuple[str, ...]] = ("notification_id", "channel")

    def add_once(self, delivery: NotificationDelivery) -> bool:
        """Queue the delivery unless it is already queued; True if this call queued it."""
        return self._insert_if_missing(delivery)
