"""HIF-112: notices and deliveries are written once, however often the fan-out runs (ADR-0028)."""

import pytest
from sqlalchemy.orm import Session

from hif_db.models import AppUser, CaseFollower, Expediente, Notification, NotificationDelivery, Project, SeiaCase
from hif_db.repositories import (
    AppUserRepository,
    CaseFollowerRepository,
    NotificationDeliveryRepository,
    NotificationRepository,
)


@pytest.fixture
def user(session: Session) -> AppUser:
    return AppUserRepository(session).add(AppUser(cognito_sub="sub-r1", email="a@example.org"))


@pytest.fixture
def case(session: Session) -> SeiaCase:
    project = Project(key="seia:21", name="Synthetic")
    session.add(project)
    session.flush()
    expediente = Expediente(project_id=project.id, seia_id=21, name="Synthetic DIA")
    session.add(expediente)
    session.flush()
    c = SeiaCase(expediente_id=expediente.id, mode="live", state="idea", kernel_sha256="b" * 64)
    session.add(c)
    session.flush()
    return c


def notice(user: AppUser, case: SeiaCase, title: str = "Te toca") -> Notification:
    return Notification(
        user_id=user.id,
        case_id=case.id,
        kind="action_required",
        title=title,
        body="Responde el ICSARA.",
        action_url=f"/casos/{case.id}",
        dedup_key=f"case:{case.id}:seq:3:action_required",
    )


def test_a_notice_is_written_once_and_never_rewritten(session: Session, user: AppUser, case: SeiaCase) -> None:
    repo = NotificationRepository(session)
    first, created = repo.add_once(notice(user, case))
    assert created
    again, created_again = repo.add_once(notice(user, case, title="Otro título"))
    assert not created_again
    assert (again.id, again.title) == (first.id, "Te toca")
    assert [n.id for n in repo.for_user(user.id)] == [first.id]


def test_a_delivery_is_queued_once(session: Session, user: AppUser, case: SeiaCase) -> None:
    stored, _ = NotificationRepository(session).add_once(notice(user, case))
    deliveries = NotificationDeliveryRepository(session)
    assert deliveries.add_once(NotificationDelivery(notification_id=stored.id, channel="email"))
    assert not deliveries.add_once(NotificationDelivery(notification_id=stored.id, channel="email"))
    queued = deliveries.one_by_key(notification_id=stored.id, channel="email")
    assert (queued.status, queued.attempts) == ("pending", 0)


def test_a_profile_sync_updates_the_user_by_subject(session: Session, user: AppUser) -> None:
    repo = AppUserRepository(session)
    synced = repo.upsert(AppUser(cognito_sub="sub-r1", email="new@example.org", display_name="Ana"))
    assert (synced.id, synced.email, synced.display_name) == (user.id, "new@example.org", "Ana")


def test_following_twice_is_a_no_op(session: Session, user: AppUser, case: SeiaCase) -> None:
    repo = CaseFollowerRepository(session)
    assert repo.insert_missing([CaseFollower(case_id=case.id, user_id=user.id)]).inserted == 1
    assert repo.insert_missing([CaseFollower(case_id=case.id, user_id=user.id)]).inserted == 0
