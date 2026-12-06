"""How an email leaves the platform: Resend in production, ``.eml`` files otherwise (ADR-0028).

A mailer either returns the provider's message id or raises ``MailerError``, saying whether a retry
could succeed. Resend's API, as documented at resend.com/docs (read 2026-12-06):

- ``POST https://api.resend.com/emails`` with ``Authorization: Bearer``; a request without a
  ``User-Agent`` is refused with 403.
- ``Idempotency-Key`` (1-256 characters) is kept 24 hours: a repeat with the same key and payload
  returns the first response without sending again; the same key with another payload is a 409. The
  key sent is the delivery's key plus a hash of the payload: a retry of the same email is deduplicated,
  and an email whose content changed between attempts (a renamed user) is a new request, not a 409.
- Retryable: 429 (rate or quota), 5xx, and 409 ``concurrent_idempotent_requests`` or
  ``resource_locked``. 401 and 403 (a bad or inactive key, an unverified domain) are retried too: they
  are configuration an operator fixes, and a permanent failure would fail the whole outbox in one pass.
  Any other 4xx needs a change to the request, so it fails the delivery at once. A response that cannot
  be read is retried.
"""

import hashlib
import json
import re
from dataclasses import dataclass
from email.message import EmailMessage as MimeMessage
from email.utils import formatdate, make_msgid
from pathlib import Path
from typing import Protocol

import httpx2
from pydantic import SecretStr

from platform_api.services.notifications.settings import NotifySettings

RESEND_URL = "https://api.resend.com/emails"
USER_AGENT = "hif-platform/0.1 (notifications)"
RETRYABLE_CONFLICTS = frozenset({"concurrent_idempotent_requests", "resource_locked"})
TIMEOUT_SECONDS = 15.0
TOO_MANY_REQUESTS = 429
SERVER_ERROR = 500
CONFIGURATION_ERRORS = frozenset({401, 403})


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
    def __init__(self, api_key: SecretStr, *, sender: str, client: httpx2.Client) -> None:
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
        digest = hashlib.sha256(json.dumps(payload, sort_keys=True).encode()).hexdigest()[:16]
        headers = {
            "Authorization": f"Bearer {self._api_key.get_secret_value()}",
            "Idempotency-Key": f"{idempotency_key}/{digest}",
            "User-Agent": USER_AGENT,
        }
        try:
            response = self.client.post(RESEND_URL, json=payload, headers=headers, timeout=TIMEOUT_SECONDS)
        except httpx2.HTTPError as exc:  # connection refused, DNS, timeouts, decoding
            raise MailerError(f"network: {type(exc).__name__}", transient=True) from exc
        body = _json_object(response)
        if response.is_success:
            message_id = body.get("id")
            if not isinstance(message_id, str) or not message_id:
                raise MailerError(f"{response.status_code} without a message id", transient=True)
            return message_id
        name = str(body.get("name", "unknown"))
        status = response.status_code
        transient = (
            status == TOO_MANY_REQUESTS
            or status >= SERVER_ERROR
            or status in CONFIGURATION_ERRORS
            or name in RETRYABLE_CONFLICTS
        )
        raise MailerError(f"{status} {name}", transient=transient)

    def close(self) -> None:
        self.client.close()


def _json_object(response: httpx2.Response) -> dict[str, object]:
    """The response body as a JSON object, or an empty one when it is not (HTML, a list, garbage)."""
    try:
        body = response.json()
    except ValueError:
        return {}
    return body if isinstance(body, dict) else {}


def mailer_from_settings(settings: NotifySettings) -> Mailer:
    if settings.uses_resend:
        return ResendMailer(settings.resend_api_key, sender=settings.from_email, client=httpx2.Client())
    return FileMailer(settings.outbox_dir, sender=settings.from_email)
