"""HIF-115: one delivery is claimed, sent and settled (ADR-0028). A fake mailer and a fixed clock."""

from datetime import timedelta

import pytest
from sqlalchemy.orm import Session

from hif_db.models import NotificationDelivery
from platform_api.services.notifications.delivery import MAX_ATTEMPTS, RETRY_DELAYS, Outcome, deliver_next
from platform_api.services.notifications.mailer import MailerError
from tests.platform.notifications.fakes import NOW, FakeMailer, make_case, make_user, queue_notice

BASE = "https://territoria.example"


def reload(session: Session, delivery: NotificationDelivery) -> NotificationDelivery:
    session.expire(delivery)
    return delivery


def test_a_due_delivery_is_sent_and_marked_sent(session: Session) -> None:
    case = make_case(session, 301)
    delivery = queue_notice(session, make_user(session, "u1"), case)
    mailer = FakeMailer()
    assert deliver_next(session, mailer, now=NOW, base_url=BASE) is Outcome.SENT
    d = reload(session, delivery)
    assert (d.status, d.attempts, d.sent_at, d.provider_message_id) == ("sent", 1, NOW, "msg-1")
    [(message, key)] = mailer.sent
    assert message.to == "u1@example.org"
    assert message.subject == "Te toca: responder el ICSARA"
    assert key == f"notification-delivery/{delivery.id}"
    assert deliver_next(session, mailer, now=NOW, base_url=BASE) is None  # nothing else is due


def test_a_delivery_not_yet_due_is_left_alone(session: Session) -> None:
    delivery = queue_notice(session, make_user(session, "u2"), make_case(session, 302))
    delivery.next_attempt_at = NOW + timedelta(seconds=1)
    session.flush()
    assert deliver_next(session, FakeMailer(), now=NOW, base_url=BASE) is None


def test_a_transient_error_is_retried_on_the_schedule_then_fails(session: Session) -> None:
    delivery = queue_notice(session, make_user(session, "u3"), make_case(session, 303))
    mailer = FakeMailer(fail=[MailerError("503 service_unavailable", transient=True) for _ in range(MAX_ATTEMPTS)])
    now = NOW
    for attempt, delay in enumerate(RETRY_DELAYS, start=1):
        assert deliver_next(session, mailer, now=now, base_url=BASE) is Outcome.RETRY
        d = reload(session, delivery)
        assert (d.status, d.attempts, d.next_attempt_at) == ("pending", attempt, now + delay)
        assert d.last_error == "503 service_unavailable"
        assert deliver_next(session, mailer, now=now + delay - timedelta(seconds=1), base_url=BASE) is None
        now += delay
    assert [int(d.total_seconds() // 60) for d in RETRY_DELAYS] == [1, 5, 15, 60]
    assert deliver_next(session, mailer, now=now, base_url=BASE) is Outcome.FAILED
    d = reload(session, delivery)
    assert (d.status, d.attempts, d.last_error) == ("failed", MAX_ATTEMPTS, "503 service_unavailable")
    assert mailer.sent == []


def test_a_retry_reuses_the_idempotency_key(session: Session) -> None:
    delivery = queue_notice(session, make_user(session, "u4"), make_case(session, 304))
    mailer = FakeMailer(fail=[MailerError("timeout", transient=True)])
    deliver_next(session, mailer, now=NOW, base_url=BASE)
    deliver_next(session, mailer, now=NOW + RETRY_DELAYS[0], base_url=BASE)
    assert [key for _, key in mailer.sent] == [f"notification-delivery/{delivery.id}"]


def test_a_permanent_error_fails_at_once(session: Session) -> None:
    delivery = queue_notice(session, make_user(session, "u5"), make_case(session, 305))
    mailer = FakeMailer(fail=[MailerError("422 invalid_parameter", transient=False)])
    assert deliver_next(session, mailer, now=NOW, base_url=BASE) is Outcome.FAILED
    d = reload(session, delivery)
    assert (d.status, d.attempts, d.last_error) == ("failed", 1, "422 invalid_parameter")


@pytest.mark.parametrize(
    ("user_kw", "reason"),
    [({"active": False}, "inactive"), ({"email_opt_out": True}, "opted out"), ({"email": None}, "no email")],
)
def test_an_ineligible_recipient_is_skipped_and_never_emailed(
    session: Session, user_kw: dict[str, object], reason: str
) -> None:
    delivery = queue_notice(session, make_user(session, "u6", **user_kw), make_case(session, 306))
    mailer = FakeMailer()
    assert deliver_next(session, mailer, now=NOW, base_url=BASE) is Outcome.SKIPPED
    d = reload(session, delivery)
    assert (d.status, d.attempts) == ("skipped", 0)
    assert d.last_error is not None
    assert reason in d.last_error
    assert mailer.sent == []


class ExplodingMailer:
    """A mailer bug or an unexpected library error: not a MailerError."""

    def send(self, _message: object, *, idempotency_key: str) -> str:
        raise RuntimeError(f"boom {idempotency_key}")


def test_an_unexpected_mailer_error_counts_as_a_failed_attempt_not_a_stuck_queue(session: Session) -> None:
    case = make_case(session, 307)
    head = queue_notice(session, make_user(session, "u7"), case, key="head")
    behind = queue_notice(session, make_user(session, "u8"), case, key="behind")
    assert deliver_next(session, ExplodingMailer(), now=NOW, base_url=BASE) is Outcome.RETRY
    h = reload(session, head)
    assert (h.status, h.attempts) == ("pending", 1)
    assert h.last_error is not None
    assert "RuntimeError" in h.last_error
    mailer = FakeMailer()
    assert deliver_next(session, mailer, now=NOW, base_url=BASE) is Outcome.SENT  # the next row is not starved
    assert reload(session, behind).status == "sent"


def test_a_sent_delivery_keeps_no_stale_error(session: Session) -> None:
    delivery = queue_notice(session, make_user(session, "u9"), make_case(session, 308))
    mailer = FakeMailer(fail=[MailerError("503 service_unavailable", transient=True)])
    deliver_next(session, mailer, now=NOW, base_url=BASE)
    deliver_next(session, mailer, now=NOW + RETRY_DELAYS[0], base_url=BASE)
    d = reload(session, delivery)
    assert (d.status, d.last_error) == ("sent", None)
