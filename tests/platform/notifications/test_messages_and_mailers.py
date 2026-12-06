"""HIF-115: the Spanish email, the file mailer and the Resend mailer (no network: httpx2.MockTransport)."""

import json
from email import message_from_bytes
from pathlib import Path

import httpx2
import pytest
from pydantic import SecretStr
from sqlalchemy.orm import Session

from hif_db.models import Notification
from platform_api.services.notifications.mailer import (
    EmailMessage,
    FileMailer,
    MailerError,
    ResendMailer,
    mailer_from_settings,
)
from platform_api.services.notifications.messages import build_email
from platform_api.services.notifications.settings import NotifySettings
from tests.platform.notifications.fakes import make_case, make_user, queue_notice

SENDER = "Territoria <notificaciones@example.org>"
MESSAGE = EmailMessage(to="ana@example.org", subject="Te toca", text="Hola", html="<p>Hola</p>")


def test_the_email_is_spanish_escaped_and_links_to_the_case(session: Session) -> None:
    case = make_case(session, 401)
    user = make_user(session, "m1", display_name="Ana <script>")
    delivery = queue_notice(session, user, case)
    notice = session.get_one(Notification, delivery.notification_id)
    notice.body = "Plazo: 5 días <hábiles> & más"
    email = build_email(notice, user, base_url="https://territoria.example/")
    url = f"https://territoria.example/casos/{case.id}"
    assert email.to == "m1@example.org"
    assert email.subject == notice.title
    assert "Hola Ana <script>," in email.text
    assert url in email.text
    assert "Plazo: 5 días <hábiles> & más" in email.text
    assert "<script>" not in email.html
    assert "Ana &lt;script&gt;" in email.html
    assert "&lt;hábiles&gt; &amp; más" in email.html
    assert f'href="{url}"' in email.html
    assert "Ver el caso" in email.html


def test_the_file_mailer_writes_one_eml_per_key(tmp_path: Path) -> None:
    mailer = FileMailer(tmp_path, sender=SENDER)
    first = mailer.send(MESSAGE, idempotency_key="notification-delivery/7")
    again = mailer.send(MESSAGE, idempotency_key="notification-delivery/7")
    assert first == again
    [path] = list(tmp_path.glob("*.eml"))
    parsed = message_from_bytes(path.read_bytes())
    assert (parsed["To"], parsed["From"], parsed["Subject"]) == ("ana@example.org", SENDER, "Te toca")
    assert parsed.is_multipart()


def resend(handler: httpx2.MockTransport) -> ResendMailer:
    return ResendMailer(SecretStr("re_test"), sender=SENDER, client=httpx2.Client(transport=handler))


def test_resend_gets_the_key_the_agent_and_the_payload() -> None:
    seen: list[httpx2.Request] = []

    def handler(request: httpx2.Request) -> httpx2.Response:
        seen.append(request)
        return httpx2.Response(200, json={"id": "49a3999c"})

    assert resend(httpx2.MockTransport(handler)).send(MESSAGE, idempotency_key="notification-delivery/9") == "49a3999c"
    [request] = seen
    assert (request.method, str(request.url)) == ("POST", "https://api.resend.com/emails")
    assert request.headers["Authorization"] == "Bearer re_test"
    key = request.headers["Idempotency-Key"]
    assert key.startswith("notification-delivery/9/")  # the delivery, then a hash of the payload
    assert len(key) <= 256
    assert request.headers["User-Agent"].startswith("hif-platform")
    body = json.loads(request.content)
    assert body == {
        "from": SENDER,
        "to": ["ana@example.org"],
        "subject": "Te toca",
        "text": "Hola",
        "html": "<p>Hola</p>",
    }


@pytest.mark.parametrize(
    ("status", "name", "transient"),
    [
        (429, "rate_limit_exceeded", True),
        (500, "application_error", True),
        (503, "service_unavailable", True),
        (409, "concurrent_idempotent_requests", True),
        (409, "invalid_idempotent_request", False),
        (422, "invalid_parameter", False),
        (403, "validation_error", True),  # unverified domain or inactive key: an operator fixes config
        (401, "missing_api_key", True),  # a bad key must not fail the whole outbox in one pass
    ],
)
def test_resend_errors_are_transient_or_permanent(status: int, name: str, transient: bool) -> None:
    def handler(_: httpx2.Request) -> httpx2.Response:
        return httpx2.Response(status, json={"name": name, "message": "nope", "statusCode": status})

    with pytest.raises(MailerError) as caught:
        resend(httpx2.MockTransport(handler)).send(MESSAGE, idempotency_key="k")
    assert caught.value.transient is transient
    assert f"{status} {name}" in str(caught.value)
    assert "re_test" not in str(caught.value)


def test_a_network_error_is_transient() -> None:
    def handler(request: httpx2.Request) -> httpx2.Response:
        raise httpx2.ConnectTimeout("timed out", request=request)

    with pytest.raises(MailerError) as caught:
        resend(httpx2.MockTransport(handler)).send(MESSAGE, idempotency_key="k")
    assert caught.value.transient


def test_the_file_mailer_is_the_default_and_resend_needs_a_key(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.chdir(tmp_path)  # no .env: the host's RESEND_API_KEY must not pick the mailer
    monkeypatch.delenv("RESEND_API_KEY", raising=False)
    assert isinstance(mailer_from_settings(NotifySettings(outbox_dir=tmp_path)), FileMailer)
    configured = NotifySettings(outbox_dir=tmp_path, resend_api_key=SecretStr("re_x"))
    assert isinstance(mailer_from_settings(configured), ResendMailer)
    assert "re_x" not in repr(configured)


def test_the_same_payload_keeps_its_key_and_a_changed_one_gets_a_new_key() -> None:
    keys: list[str] = []

    def handler(request: httpx2.Request) -> httpx2.Response:
        keys.append(request.headers["Idempotency-Key"])
        return httpx2.Response(200, json={"id": "x"})

    mailer = resend(httpx2.MockTransport(handler))
    mailer.send(MESSAGE, idempotency_key="notification-delivery/9")
    mailer.send(MESSAGE, idempotency_key="notification-delivery/9")
    renamed = EmailMessage(to=MESSAGE.to, subject=MESSAGE.subject, text="Hola Ana", html=MESSAGE.html)
    mailer.send(renamed, idempotency_key="notification-delivery/9")
    assert keys[0] == keys[1] != keys[2]


@pytest.mark.parametrize(
    "response",
    [
        httpx2.Response(200, text="<html>oops</html>"),
        httpx2.Response(200, json={"no": "id"}),
        httpx2.Response(502, json=["not", "an", "object"]),
        httpx2.Response(500, text="not json"),
    ],
)
def test_a_malformed_response_is_a_transient_mailer_error(response: httpx2.Response) -> None:
    with pytest.raises(MailerError) as caught:
        resend(httpx2.MockTransport(lambda _: response)).send(MESSAGE, idempotency_key="k")
    assert caught.value.transient
