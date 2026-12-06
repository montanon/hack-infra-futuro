"""Test doubles for the delivery worker: a mailer that records what it sends, and fixtures' rows."""

from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any

from sqlalchemy.orm import Session

from hif_db.models import AppUser, Expediente, Notification, NotificationDelivery, Project, SeiaCase
from platform_api.services.notifications.mailer import EmailMessage, MailerError

NOW = datetime(2026, 12, 6, 9, 0, tzinfo=UTC)


@dataclass
class FakeMailer:
    """Records each send. ``fail`` holds the errors to raise, one per call, before it starts succeeding."""

    sent: list[tuple[EmailMessage, str]] = field(default_factory=list)
    fail: list[MailerError] = field(default_factory=list)

    def send(self, message: EmailMessage, *, idempotency_key: str) -> str:
        if self.fail:
            raise self.fail.pop(0)
        self.sent.append((message, idempotency_key))
        return f"msg-{len(self.sent)}"


def make_case(session: Session, seia_id: int) -> SeiaCase:
    project = Project(key=f"seia:{seia_id}", name="Parque Eólico Ejemplo")
    session.add(project)
    session.flush()
    expediente = Expediente(project_id=project.id, seia_id=seia_id, name="Parque Eólico Ejemplo")
    session.add(expediente)
    session.flush()
    case = SeiaCase(expediente_id=expediente.id, mode="live", state="admitted", kernel_sha256="c" * 64)
    session.add(case)
    session.flush()
    return case


def make_user(session: Session, sub: str, **kw: Any) -> AppUser:
    values: dict[str, Any] = {"cognito_sub": sub, "email": f"{sub}@example.org", "display_name": "Ana"} | kw
    user = AppUser(**values)
    session.add(user)
    session.flush()
    return user


def queue_notice(session: Session, user: AppUser, case: SeiaCase, key: str = "k1") -> NotificationDelivery:
    notice = Notification(
        user_id=user.id,
        case_id=case.id,
        kind="action_required",
        title="Te toca: responder el ICSARA",
        body="El SEA emitió el ICSARA. Tienes que presentar la Adenda.",
        action_url=f"/casos/{case.id}",
        dedup_key=key,
    )
    session.add(notice)
    session.flush()
    delivery = NotificationDelivery(notification_id=notice.id, channel="email", next_attempt_at=NOW)
    session.add(delivery)
    session.flush()
    return delivery
