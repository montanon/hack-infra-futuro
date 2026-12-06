"""Claim one due delivery, send it, settle it (ADR-0028).

Each delivery is handled in its own transaction: the row stays locked (``SKIP LOCKED``) while the
mailer runs, so another worker passes over it, and a crash rolls the claim back for a later pass. The
provider's idempotency key is the delivery id, the same on every attempt, so a send whose outcome was
lost is not sent twice.

A transient error is retried after 1, 5, 15 and 60 minutes; the fifth failure marks the delivery
``failed``. A permanent error fails it at once. A recipient who is inactive, opted out or has no
email by send time is ``skipped``: preferences are read when sending, not when queueing.
"""

from collections.abc import Callable
from datetime import datetime, timedelta
from enum import StrEnum

from sqlalchemy.orm import Session

from hif_db.models import AppUser
from hif_db.repositories import NotificationDeliveryRepository
from hif_db.service import DatabaseService
from platform_api.services.notifications.mailer import Mailer, MailerError
from platform_api.services.notifications.messages import build_email

RETRY_DELAYS = (timedelta(minutes=1), timedelta(minutes=5), timedelta(minutes=15), timedelta(minutes=60))
MAX_ATTEMPTS = len(RETRY_DELAYS) + 1


class Outcome(StrEnum):
    SENT = "sent"
    RETRY = "retry"
    FAILED = "failed"
    SKIPPED = "skipped"


def idempotency_key(delivery_id: int) -> str:
    return f"notification-delivery/{delivery_id}"


def deliver_next(session: Session, mailer: Mailer, *, now: datetime, base_url: str) -> Outcome | None:
    """Handle the oldest due delivery inside the caller's transaction; None when nothing is due."""
    repo = NotificationDeliveryRepository(session)
    due = repo.claim_next_due(now)
    if due is None:
        return None
    delivery_id = due.delivery.id
    reason = _ineligible(due.user)
    if reason is not None:
        repo.mark_skipped(delivery_id, reason=reason)
        return Outcome.SKIPPED
    attempts = due.delivery.attempts + 1
    message = build_email(due.notice, due.user, base_url=base_url)
    try:
        provider_id = mailer.send(message, idempotency_key=idempotency_key(delivery_id))
    except MailerError as exc:
        if exc.transient and attempts < MAX_ATTEMPTS:
            repo.mark_retry(
                delivery_id, attempts=attempts, next_attempt_at=now + RETRY_DELAYS[attempts - 1], error=str(exc)
            )
            return Outcome.RETRY
        repo.mark_failed(delivery_id, attempts=attempts, error=str(exc))
        return Outcome.FAILED
    repo.mark_sent(delivery_id, at=now, attempts=attempts, provider_message_id=provider_id)
    return Outcome.SENT


def deliver_due(
    db: DatabaseService, mailer: Mailer, *, now: Callable[[], datetime], base_url: str, limit: int
) -> list[Outcome]:
    """One pass: up to ``limit`` deliveries, one transaction each, until nothing is due."""
    outcomes: list[Outcome] = []
    while len(outcomes) < limit:
        with db.transaction() as session:
            outcome = deliver_next(session, mailer, now=now(), base_url=base_url)
        if outcome is None:
            break
        outcomes.append(outcome)
    return outcomes


def _ineligible(user: AppUser) -> str | None:
    if not user.active:
        return "recipient inactive"
    if user.email_opt_out:
        return "recipient opted out of email"
    if not user.email:
        return "recipient has no email"
    return None
