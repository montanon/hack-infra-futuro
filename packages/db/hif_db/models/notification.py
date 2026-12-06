"""Users and the notices they get when a case needs them (ADR-0028, HIF-112).

A user is one Cognito subject (HIF-111); the email comes from a verified ID token, because access
tokens carry none. A user reaches a case in three ways: as a member of the expediente's titular or
evaluating organisation, as a member of an organisation assigned to the case in a kernel role, or
by following it.

``notification`` is the in-app inbox and ``notification_delivery`` the outbox the delivery worker
drains. Both are written in the case step's transaction, so a notice exists if and only if its step
committed; ``(user_id, dedup_key)`` and ``(notification_id, channel)`` make a retried step or fan-out
a no-op.
"""

from datetime import datetime
from typing import Any

from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    DateTime,
    Index,
    Integer,
    Text,
    UniqueConstraint,
    column,
    func,
)
from sqlmodel import Field

from hif_db.models._base import Timestamped, fk_field, id_field, one_of

NOTIFICATION_KINDS = ("action_required", "state_changed", "deadline_due")
CHANNELS = ("email",)
DELIVERY_STATUSES = ("pending", "sent", "failed", "skipped")


def _flag(default: bool) -> Any:
    return Field(
        default=default,
        sa_type=Boolean,
        sa_column_kwargs={"server_default": "true" if default else "false", "nullable": False},
    )


class AppUser(Timestamped, table=True):
    """A person who signs in. Rows are created by the first profile sync, never by an import."""

    __tablename__ = "app_user"
    __table_args__ = (
        UniqueConstraint("cognito_sub"),
        CheckConstraint("cognito_sub <> ''", name="cognito_sub_not_empty"),
    )

    id: int = id_field()  # set by the database at flush; never read before
    cognito_sub: str = Field(max_length=128)
    email: str | None = Field(default=None, max_length=320)  # none until the first profile sync
    display_name: str | None = None
    active: bool = _flag(True)
    email_opt_out: bool = _flag(False)


class OrganizationMember(Timestamped, table=True):
    """A user acts for an organisation: a titular company, a SEA office, an agency."""

    __tablename__ = "organization_member"
    __table_args__ = (UniqueConstraint("user_id", "organization_id"),)

    id: int = id_field()  # set by the database at flush; never read before
    user_id: int = fk_field("app_user.id")
    organization_id: int = fk_field("organization.id")


class CaseFollower(Timestamped, table=True):
    """A user, typically a citizen, who asked to hear about a case."""

    __tablename__ = "case_follower"
    __table_args__ = (UniqueConstraint("case_id", "user_id"),)

    id: int = id_field()  # set by the database at flush; never read before
    case_id: int = fk_field("seia_case.id")
    user_id: int = fk_field("app_user.id")


class CaseAssignment(Timestamped, table=True):
    """An organisation plays a kernel role on a case beyond the expediente's titular and evaluating
    office, such as an agency reporting (``oaeca``). ``role`` is a kernel ``Actor`` value stored as
    text with no CHECK, like ``case_event.actor`` (design §5.5)."""

    __tablename__ = "case_assignment"
    __table_args__ = (UniqueConstraint("case_id", "organization_id", "role"),)

    id: int = id_field()  # set by the database at flush; never read before
    case_id: int = fk_field("seia_case.id")
    organization_id: int = fk_field("organization.id")
    role: str = Field(sa_type=Text)


class Notification(Timestamped, table=True):
    """One notice in a user's inbox. ``dedup_key`` names what caused it (``case:{id}:seq:{seq}`` for a step: one per user per step, whatever its kind)."""

    __tablename__ = "notification"
    __table_args__ = (
        UniqueConstraint("user_id", "dedup_key"),
        one_of("kind", NOTIFICATION_KINDS, "kind"),
        CheckConstraint("title <> ''", name="title_not_empty"),
        CheckConstraint("dedup_key <> ''", name="dedup_key_not_empty"),
        Index(None, "user_id", "id"),  # the inbox, newest first (keyset on id); also serves the user FK
        Index(None, "user_id", "read_at", "id"),  # the unread list and count
    )

    id: int = id_field()  # set by the database at flush; never read before
    # Indexed by the composites above, not on its own.
    user_id: int = Field(foreign_key="app_user.id", ondelete="RESTRICT", sa_type=BigInteger)
    case_id: int = fk_field("seia_case.id")
    case_event_id: int | None = fk_field("case_event.id", nullable=True)  # none for a deadline reminder
    kind: str = Field(max_length=20)
    title: str
    body: str
    action_url: str
    dedup_key: str = Field(max_length=200)
    read_at: datetime | None = Field(default=None, sa_type=DateTime(timezone=True))


class NotificationDelivery(Timestamped, table=True):
    """One notice sent on one channel: the outbox row the delivery worker claims (ADR-0028)."""

    __tablename__ = "notification_delivery"
    __table_args__ = (
        UniqueConstraint("notification_id", "channel"),
        one_of("channel", CHANNELS, "channel"),
        one_of("status", DELIVERY_STATUSES, "status"),
        CheckConstraint("attempts >= 0", name="attempts_non_negative"),
        CheckConstraint("status <> 'sent' OR sent_at IS NOT NULL", name="sent_has_sent_at"),
        Index(
            "ix_notification_delivery_due",
            "next_attempt_at",
            postgresql_where=column("status") == "pending",
        ),
    )

    id: int = id_field()  # set by the database at flush; never read before
    notification_id: int = fk_field("notification.id")
    channel: str = Field(max_length=12)
    status: str = Field(default="pending", max_length=12, sa_column_kwargs={"server_default": "pending"})
    attempts: int = Field(default=0, sa_type=Integer, sa_column_kwargs={"server_default": "0"})
    next_attempt_at: datetime = Field(  # server default: due at once
        default=None,
        sa_type=DateTime(timezone=True),
        sa_column_kwargs={"server_default": func.now(), "nullable": False},
    )
    last_error: str | None = None
    sent_at: datetime | None = Field(default=None, sa_type=DateTime(timezone=True))
    provider_message_id: str | None = Field(default=None, max_length=200)
