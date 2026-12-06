"""HIF-112: users, memberships, followers, assignments, the inbox and the delivery outbox (ADR-0028).
Every key and CHECK rejects a bad row on real Postgres."""

from datetime import UTC, datetime
from typing import Any

import pytest
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from sqlmodel import SQLModel

from hif_db.models import (
    AppUser,
    CaseAssignment,
    CaseFollower,
    Expediente,
    Notification,
    NotificationDelivery,
    Organization,
    OrganizationMember,
    Project,
    SeiaCase,
)

KERNEL = "a" * 64


def rejects(session: Session, *rows: SQLModel) -> None:
    savepoint = session.begin_nested()
    session.add_all(rows)
    with pytest.raises(IntegrityError):
        session.flush()
    savepoint.rollback()


def add(session: Session, *rows: SQLModel) -> None:
    session.add_all(rows)
    session.flush()


@pytest.fixture
def user(session: Session) -> AppUser:
    u = AppUser(cognito_sub="sub-1", email="titular@example.org", display_name="Titular")
    add(session, u)
    return u


@pytest.fixture
def org(session: Session) -> Organization:
    o = Organization(slug="minera-ejemplo", name="Minera Ejemplo", kind="company")
    add(session, o)
    return o


@pytest.fixture
def case(session: Session) -> SeiaCase:
    project = Project(key="seia:11", name="Synthetic")
    add(session, project)
    expediente = Expediente(project_id=project.id, seia_id=11, name="Synthetic DIA")
    add(session, expediente)
    c = SeiaCase(expediente_id=expediente.id, mode="live", state="idea", kernel_sha256=KERNEL)
    add(session, c)
    return c


def notice(user: AppUser, case: SeiaCase, **kw: Any) -> Notification:
    values: dict[str, Any] = {
        "user_id": user.id,
        "case_id": case.id,
        "kind": "state_changed",
        "title": "El caso cambió de estado",
        "body": "Admitido a trámite.",
        "action_url": f"/casos/{case.id}",
        "dedup_key": f"case:{case.id}:seq:1:state_changed",
    } | kw
    return Notification(**values)


def test_a_user_is_one_cognito_subject(session: Session, user: AppUser) -> None:
    assert user.active is True
    assert user.email_opt_out is False
    rejects(session, AppUser(cognito_sub="sub-1", email="other@example.org"))
    rejects(session, AppUser(cognito_sub=""))  # an empty subject identifies nobody
    add(session, AppUser(cognito_sub="sub-2"))  # the email arrives with the first profile sync


def test_membership_follow_and_assignment_are_unique(
    session: Session, user: AppUser, org: Organization, case: SeiaCase
) -> None:
    add(session, OrganizationMember(user_id=user.id, organization_id=org.id))
    rejects(session, OrganizationMember(user_id=user.id, organization_id=org.id))
    add(session, CaseFollower(case_id=case.id, user_id=user.id))
    rejects(session, CaseFollower(case_id=case.id, user_id=user.id))
    add(session, CaseAssignment(case_id=case.id, organization_id=org.id, role="oaeca"))
    rejects(session, CaseAssignment(case_id=case.id, organization_id=org.id, role="oaeca"))
    add(session, CaseAssignment(case_id=case.id, organization_id=org.id, role="sea"))  # another role is fine


def test_one_notice_per_user_and_dedup_key(session: Session, user: AppUser, case: SeiaCase) -> None:
    first = notice(user, case)
    add(session, first)
    assert first.read_at is None
    rejects(session, notice(user, case, title="again"))
    other = AppUser(cognito_sub="sub-3")
    add(session, other)
    add(session, notice(other, case))  # the same step notifies another user


def test_notice_kind_and_text_are_checked(session: Session, user: AppUser, case: SeiaCase) -> None:
    rejects(session, notice(user, case, kind="gossip", dedup_key="k1"))
    rejects(session, notice(user, case, title="", dedup_key="k2"))
    rejects(session, notice(user, case, dedup_key=""))
    for i, kind in enumerate(("action_required", "state_changed", "deadline_due")):
        add(session, notice(user, case, kind=kind, dedup_key=f"ok{i}"))


def test_one_delivery_per_notice_and_channel(session: Session, user: AppUser, case: SeiaCase) -> None:
    n = notice(user, case)
    add(session, n)
    d = NotificationDelivery(notification_id=n.id, channel="email")
    add(session, d)
    assert (d.status, d.attempts) == ("pending", 0)
    assert d.next_attempt_at is not None
    rejects(session, NotificationDelivery(notification_id=n.id, channel="email"))
    rejects(session, NotificationDelivery(notification_id=n.id, channel="sms"))


def test_delivery_status_and_attempts_are_checked(session: Session, user: AppUser, case: SeiaCase) -> None:
    n = notice(user, case)
    add(session, n)
    rejects(session, NotificationDelivery(notification_id=n.id, channel="email", status="lost"))
    rejects(session, NotificationDelivery(notification_id=n.id, channel="email", attempts=-1))
    # a sent delivery says when
    rejects(session, NotificationDelivery(notification_id=n.id, channel="email", status="sent"))
    sent = NotificationDelivery(
        notification_id=n.id, channel="email", status="sent", attempts=1, sent_at=datetime.now(UTC)
    )
    add(session, sent)
