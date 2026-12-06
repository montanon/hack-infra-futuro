"""The email a notice becomes: Spanish, plain text plus HTML, every value escaped, a link to the case."""

from html import escape

from hif_db.models import AppUser, Notification
from platform_api.services.notifications.mailer import EmailMessage

FOOTER = "Recibes este correo porque participas en este caso o lo sigues en Territoria."


def build_email(notice: Notification, user: AppUser, *, base_url: str) -> EmailMessage:
    """``user`` must have an email: the worker skips recipients without one before building."""
    if not user.email:
        raise ValueError(f"user {user.id} has no email")
    url = base_url.rstrip("/") + notice.action_url
    greeting = f"Hola {user.display_name}," if user.display_name else "Hola,"
    text = f"{greeting}\n\n{notice.body}\n\nVer el caso: {url}\n\n--\n{FOOTER}\n"
    html = (
        '<div style="font-family:system-ui,sans-serif;font-size:15px;line-height:1.5;color:#1a1a1a">'
        f"<p>{escape(greeting)}</p>"
        f"<p>{escape(notice.body)}</p>"
        f'<p><a href="{escape(url, quote=True)}" '
        'style="display:inline-block;padding:10px 16px;background:#0b5d3b;color:#fff;'
        'text-decoration:none;border-radius:6px">Ver el caso</a></p>'
        f'<p style="font-size:12px;color:#666">{escape(FOOTER)}</p>'
        "</div>"
    )
    return EmailMessage(to=user.email, subject=notice.title, text=text, html=html)
