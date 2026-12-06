"""Repositories for users, their links to cases, and notices (ADR-0028).

A notice and its delivery are inserted only if missing: the fan-out in a retried step finds them
already there and changes nothing, so a step can never notify anyone twice.
"""

from typing import ClassVar

from sqlalchemy import select
from sqlmodel import col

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
    """Keyed by the Cognito subject, which never changes; a profile sync updates the rest."""

    model = AppUser
    natural_key: ClassVar[tuple[str, ...]] = ("cognito_sub",)


class OrganizationMemberRepository(BaseRepository[OrganizationMember]):
    model = OrganizationMember
    natural_key: ClassVar[tuple[str, ...]] = ("user_id", "organization_id")


class CaseFollowerRepository(BaseRepository[CaseFollower]):
    model = CaseFollower
    natural_key: ClassVar[tuple[str, ...]] = ("case_id", "user_id")


class CaseAssignmentRepository(BaseRepository[CaseAssignment]):
    model = CaseAssignment
    natural_key: ClassVar[tuple[str, ...]] = ("case_id", "organization_id", "role")


class NotificationRepository(BaseRepository[Notification]):
    """A notice, once written, is never rewritten by a later fan-out: only reading it changes it."""

    model = Notification
    natural_key: ClassVar[tuple[str, ...]] = ("user_id", "dedup_key")

    def add_once(self, notice: Notification) -> tuple[Notification, bool]:
        """Insert the notice unless the user already has one with its dedup key. Returns the stored
        notice and whether this call created it."""
        created = self.insert_missing([notice]).inserted == 1
        return self.one_by_key(user_id=notice.user_id, dedup_key=notice.dedup_key), created

    def for_user(self, user_id: int) -> list[Notification]:
        """The user's notices, newest first."""
        stmt = select(Notification).where(col(Notification.user_id) == user_id).order_by(col(Notification.id).desc())
        return list(self.session.scalars(stmt))


class NotificationDeliveryRepository(BaseRepository[NotificationDelivery]):
    """The outbox. The fan-out adds rows; the delivery worker (HIF-115) claims and settles them."""

    model = NotificationDelivery
    natural_key: ClassVar[tuple[str, ...]] = ("notification_id", "channel")

    def add_once(self, delivery: NotificationDelivery) -> bool:
        """Queue the delivery unless it is already queued; True if this call queued it."""
        return self.insert_missing([delivery]).inserted == 1
