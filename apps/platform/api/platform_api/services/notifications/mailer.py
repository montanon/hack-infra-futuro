"""How an email leaves the platform: Resend in production, ``.eml`` files otherwise (ADR-0028).

A mailer either returns the provider's message id or raises ``MailerError``, saying whether a retry
could succeed. Resend's API, as documented at resend.com/docs (read 2026-12-06):

- ``POST https://api.resend.com/emails`` with ``Authorization: Bearer``; a request without a
  ``User-Agent`` is refused with 403.
- ``Idempotency-Key`` (1-256 characters) is kept 24 hours: a repeat with the same key and payload
  returns the first response without sending again. The worker's key is per delivery, not per attempt,
  so a retry after an unknown outcome is deduplicated.
- Retryable: 429 (rate or quota), 5xx, and 409 ``concurrent_idempotent_requests`` or
  ``resource_locked``. Any other 4xx needs a change to the request, so it fails the delivery at once.
"""

import re
from dataclasses import dataclass
from email.message import EmailMessage as MimeMessage
from email.utils import formatdate, make_msgid
from pathlib import Path
from typing import Protocol

import httpx
from pydantic import SecretStr

from platform_api.services.notifications.settings import NotifySettings

RESEND_URL = "https://api.resend.com/emails"
USER_AGENT = "hif-platform/0.1 (notifications)"
RETRYABLE_CONFLICTS = frozenset({"concurrent_idempotent_requests", "resource_locked"})
TIMEOUT_SECONDS = 15.0
TOO_MANY_REQUESTS = 429
SERVER_ERROR = 500


@dataclass(frozen=True)
class EmailMessage:
    to: str
    subject: str
    text: str
    html: str


class MailerError(Exception):
    """A send that did not go through. ``transient``: the same request may succeed later."""

    def __init__(self, message: str, *, transient: bool) -> None:
        super().__init__(message)
        self.transient = transient


class Mailer(Protocol):
    def send(self, message: EmailMessage, *, idempotency_key: str) -> str:
        """Send ``message`` once per ``idempotency_key``; return the provider's message id."""
        ...


class FileMailer:
    """Writes each email to ``<outbox_dir>/<key>.eml``; the same key overwrites the same file."""

    def __init__(self, outbox_dir: Path, *, sender: str) -> None:
        self.outbox_dir = outbox_dir
        self.sender = sender

    def send(self, message: EmailMessage, *, idempotency_key: str) -> str:
        mime = MimeMessage()
        mime["From"] = self.sender
        mime["To"] = message.to
        mime["Subject"] = message.subject
        mime["Date"] = formatdate(localtime=False)
        mime["Message-ID"] = make_msgid(domain="localhost")
        mime.set_content(message.text)
        mime.add_alternative(message.html, subtype="html")
        self.outbox_dir.mkdir(parents=True, exist_ok=True)
        name = re.sub(r"[^A-Za-z0-9._-]", "_", idempotency_key) + ".eml"
        (self.outbox_dir / name).write_bytes(bytes(mime))
        return f"file:{name}"


class ResendMailer:
    def __init__(self, api_key: SecretStr, *, sender: str, client: httpx.Client) -> None:
        self._api_key = api_key
        self.sender = sender
        self.client = client

    def send(self, message: EmailMessage, *, idempotency_key: str) -> str:
        payload = {
            "from": self.sender,
            "to": [message.to],
            "subject": message.subject,
            "text": message.text,
            "html": message.html,
        }
        headers = {
            "Authorization": f"Bearer {self._api_key.get_secret_value()}",
            "Idempotency-Key": idempotency_key,
            "User-Agent": USER_AGENT,
        }
        try:
            response = self.client.post(RESEND_URL, json=payload, headers=headers, timeout=TIMEOUT_SECONDS)
        except httpx.TransportError as exc:  # connection refused, DNS, timeouts
            raise MailerError(f"network: {type(exc).__name__}", transient=True) from exc
        if response.is_success:
            return str(response.json()["id"])
        name = _error_name(response)
        transient = (
            response.status_code == TOO_MANY_REQUESTS
            or response.status_code >= SERVER_ERROR
            or name in RETRYABLE_CONFLICTS
        )
        raise MailerError(f"{response.status_code} {name}", transient=transient)


def _error_name(response: httpx.Response) -> str:
    try:
        return str(response.json().get("name", "unknown"))
    except ValueError:
        return "unknown"


def mailer_from_settings(settings: NotifySettings) -> Mailer:
    if settings.uses_resend:
        return ResendMailer(settings.resend_api_key, sender=settings.from_email, client=httpx.Client())
    return FileMailer(settings.outbox_dir, sender=settings.from_email)
