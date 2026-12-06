"""Repositories for users, their links to cases, and notices (ADR-0028).

A notice and its delivery are inserted only if missing: the fan-out in a retried step finds them
already there and changes nothing, so a step can never notify anyone twice.
"""

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import datetime
from typing import Any, ClassVar, NoReturn, cast

from sqlalchemy import delete, func, select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.engine import CursorResult
from sqlalchemy.orm import Session
from sqlmodel import SQLModel, col

from hif_db.models import (
    AppUser,
    CaseAssignment,
    CaseFollower,
    Expediente,
    Notification,
    NotificationDelivery,
    OrganizationMember,
    SeiaCase,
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

    def follow(self, case_id: int, user_id: int) -> None:
        """Following twice is a no-op."""
        self.session.execute(insert(CaseFollower).values(case_id=case_id, user_id=user_id).on_conflict_do_nothing())

    def unfollow(self, case_id: int, user_id: int) -> None:
        self.session.execute(
            delete(CaseFollower).where(col(CaseFollower.case_id) == case_id, col(CaseFollower.user_id) == user_id)
        )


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

    def for_user(
        self, user_id: int, *, limit: int = 50, before_id: int | None = None, unread: bool = False
    ) -> list[Notification]:
        """One page of the user's notices, newest first; pass the last id seen as ``before_id`` for the next."""
        if limit < 1:
            raise ValueError(f"limit must be at least 1, got {limit}")
        where: list[Any] = [col(Notification.user_id) == user_id]
        if before_id is not None:
            where.append(col(Notification.id) < before_id)
        if unread:
            where.append(col(Notification.read_at).is_(None))
        stmt = select(Notification).where(*where).order_by(col(Notification.id).desc()).limit(limit)
        return list(self.session.scalars(stmt))

    def unread_count(self, user_id: int) -> int:
        stmt = select(func.count()).where(col(Notification.user_id) == user_id, col(Notification.read_at).is_(None))
        return int(self.session.scalar(stmt) or 0)

    def mark_read(self, user_id: int, notice_id: int) -> bool:
        """Mark one of the user's notices read (idempotent: a read notice keeps its first ``read_at``).
        False when the user has no such notice."""
        notice = self.session.get(Notification, notice_id)
        if notice is None or notice.user_id != user_id:
            return False
        if notice.read_at is None:
            self.session.execute(
                update(Notification)
                .where(col(Notification.id) == notice_id, col(Notification.read_at).is_(None))
                .values(read_at=func.now())
            )
            self.session.expire(notice)
        return True

    def mark_all_read(self, user_id: int) -> int:
        """Mark every unread notice of the user read; returns how many changed."""
        stmt = (
            update(Notification)
            .where(col(Notification.user_id) == user_id, col(Notification.read_at).is_(None))
            .values(read_at=func.now())
        )
        changed = cast("CursorResult[Any]", self.session.execute(stmt)).rowcount
        self.session.expire_all()
        return changed


@dataclass(frozen=True)
class DueDelivery:
    """A claimed delivery, the notice it carries and the user it goes to."""

    delivery: NotificationDelivery
    notice: Notification
    user: AppUser


class NotificationDeliveryRepository(_WriteOnce[NotificationDelivery]):
    """The outbox. The fan-out adds rows; the delivery worker (HIF-115) claims and settles them."""

    model = NotificationDelivery
    natural_key: ClassVar[tuple[str, ...]] = ("notification_id", "channel")

    def add_once(self, delivery: NotificationDelivery) -> bool:
        """Queue the delivery unless it is already queued; True if this call queued it."""
        return self._insert_if_missing(delivery)

    # ── the delivery worker (HIF-115) ───────────────────────────────────────────────

    def claim_next_due(self, now: datetime) -> DueDelivery | None:
        """Lock the oldest pending delivery due by ``now``, with its notice and recipient, for the rest of
        the caller's transaction. Rows another worker holds are skipped, never waited on (ADR-0028)."""
        stmt = (
            select(NotificationDelivery, Notification, AppUser)
            .join(Notification, col(Notification.id) == col(NotificationDelivery.notification_id))
            .join(AppUser, col(AppUser.id) == col(Notification.user_id))
            .where(col(NotificationDelivery.status) == "pending", col(NotificationDelivery.next_attempt_at) <= now)
            .order_by(col(NotificationDelivery.next_attempt_at), col(NotificationDelivery.id))
            .limit(1)
            .with_for_update(skip_locked=True, of=NotificationDelivery)
        )
        row = self.session.execute(stmt).first()
        if row is None:
            return None
        delivery, notice, user = row
        return DueDelivery(delivery=delivery, notice=notice, user=user)

    def mark_sent(self, delivery_id: int, *, at: datetime, attempts: int, provider_message_id: str) -> None:
        self._settle(
            delivery_id,
            status="sent",
            attempts=attempts,
            sent_at=at,
            provider_message_id=provider_message_id,
            last_error=None,
        )

    def mark_retry(self, delivery_id: int, *, attempts: int, next_attempt_at: datetime, error: str) -> None:
        self._settle(
            delivery_id, status="pending", attempts=attempts, next_attempt_at=next_attempt_at, last_error=error
        )

    def mark_failed(self, delivery_id: int, *, attempts: int, error: str) -> None:
        self._settle(delivery_id, status="failed", attempts=attempts, last_error=error)

    def mark_skipped(self, delivery_id: int, *, reason: str) -> None:
        self._settle(delivery_id, status="skipped", last_error=reason)

    def _settle(self, delivery_id: int, **values: Any) -> None:
        stmt = (
            update(NotificationDelivery)
            .where(col(NotificationDelivery.id) == delivery_id)
            .values(**values, updated_at=func.now())
        )
        self.session.execute(stmt)
        self.session.expire(self.session.get_one(NotificationDelivery, delivery_id))


FOLLOWER_ROLE = "citizen"
"""A follower acts, if at all, as the kernel's ``citizen`` (observations in a participation process)."""


@dataclass(frozen=True)
class CaseMember:
    """An active user who hears about a case, and the kernel role they play on it."""

    user_id: int
    role: str
    email_opt_out: bool


class CaseAudienceQueries:
    """Who a case's steps are told to (ADR-0028): members of the expediente's titular (``titular``) and
    evaluating office (``sea``), members of organisations assigned to the case in a role, and followers
    (``citizen``). Inactive users are left out. A user may appear once per role."""

    def __init__(self, session: Session) -> None:
        self.session = session

    def members(self, case_id: int) -> list[CaseMember]:
        case = self.session.get_one(SeiaCase, case_id)
        orgs: list[tuple[int, str]] = []
        if case.expediente_id is not None:
            expediente = self.session.get_one(Expediente, case.expediente_id)
            if expediente.titular_id is not None:
                orgs.append((expediente.titular_id, "titular"))
            if expediente.evaluating_office_id is not None:
                orgs.append((expediente.evaluating_office_id, "sea"))
        assigned = select(col(CaseAssignment.organization_id), col(CaseAssignment.role)).where(
            col(CaseAssignment.case_id) == case_id
        )
        orgs += [(org, role) for org, role in self.session.execute(assigned)]
        found: set[CaseMember] = set()
        for org, role in orgs:
            stmt = (
                select(col(AppUser.id), col(AppUser.email_opt_out))
                .join(OrganizationMember, col(OrganizationMember.user_id) == col(AppUser.id))
                .where(col(OrganizationMember.organization_id) == org, col(AppUser.active))
            )
            found |= {CaseMember(user_id, role, opt_out) for user_id, opt_out in self.session.execute(stmt)}
        followers = (
            select(col(AppUser.id), col(AppUser.email_opt_out))
            .join(CaseFollower, col(CaseFollower.user_id) == col(AppUser.id))
            .where(col(CaseFollower.case_id) == case_id, col(AppUser.active))
        )
        found |= {CaseMember(user_id, FOLLOWER_ROLE, opt_out) for user_id, opt_out in self.session.execute(followers)}
        return sorted(found, key=lambda m: (m.user_id, m.role))

    # ── the delivery worker (HIF-115) ───────────────────────────────────────────────
