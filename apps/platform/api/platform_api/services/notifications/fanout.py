"""The fan-out (ADR-0028): each accepted kernel step writes its notices and email deliveries in the
step's own transaction, so a step that rolls back leaves no notice and a kept step always has them.

Who hears: the case's audience (``CaseAudienceQueries``). A user whose roles have an enabled event
in the new state gets ``action_required`` with those events; everyone else gets ``state_changed``.
One notice per user per step; the user who fired the step gets none; ``replay`` cases get none.
"""

from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session
from sqlmodel import col

from hif_db.models import AppUser, CaseEvent, Expediente, Notification, NotificationDelivery, Project, SeiaCase
from hif_db.repositories import (
    CaseAudienceQueries,
    CaseMember,
    NotificationDeliveryRepository,
    NotificationRepository,
)
from platform_api.services import seia_fsm_gen as fsm
from platform_api.services.notifications.labels import actor_label, event_label, state_label

SILENT_MODES = frozenset({"replay"})
"""A replay re-runs history already lived; telling people again would be noise."""


@dataclass(frozen=True)
class Action:
    """An event a role may fire from the new state, with the law that allows it."""

    event: fsm.Event
    legal_source: str


@dataclass(frozen=True)
class Notice:
    kind: str
    title: str
    body: str


def on_step(
    session: Session,
    case: SeiaCase,
    step: CaseEvent,
    move: fsm.Transition,
    *,
    actions: Callable[[str], Sequence[Action]],
    triggered_by: str | None = None,
    now: datetime | None = None,
) -> int:
    """Write the step's notices and their email deliveries; returns how many notices it wrote.

    ``actions(role)`` is what a kernel role may do in the new state, asked only for roles present.
    ``triggered_by`` is the Cognito ``sub`` of the user who fired the step, when a person did; a user
    with no ``app_user`` row is never in the audience, so an unknown ``sub`` excludes no one and
    needs nothing. ``step`` is the logged row,
    ``move`` the kernel row it records."""
    if case.mode in SILENT_MODES:
        return 0
    actor = _user_id(session, triggered_by)
    by_user: dict[int, list[CaseMember]] = {}
    for member in CaseAudienceQueries(session).members(case.id):
        if member.user_id != actor:
            by_user.setdefault(member.user_id, []).append(member)
    if not by_user:
        return 0
    project = project_name(session, case)
    due = now or datetime.now(UTC)
    moves: dict[str, Sequence[Action]] = {}
    written = 0
    for user_id, roles in by_user.items():
        todo = _dedupe([a for m in roles for a in moves.setdefault(m.role, actions(m.role))])
        notice = compose(project, move, todo)
        # One notice per user per step, whatever its kind.
        key = f"case:{case.id}:seq:{step.seq}"
        written += write_notice(
            session,
            user_id,
            case.id,
            notice,
            key,
            screen=reader_screen(m.role for m in roles),
            email=not roles[0].email_opt_out,
            due=due,
            step_id=step.id,
        )
    return written


def write_notice(
    session: Session,
    user_id: int,
    case_id: int,
    notice: Notice,
    dedup_key: str,
    *,
    screen: str,
    email: bool,
    due: datetime,
    step_id: int | None = None,
) -> int:
    """Write one notice and, when ``email``, its pending email delivery; 0 if the key was already used."""
    stored, created = NotificationRepository(session).add_once(
        Notification(
            user_id=user_id,
            case_id=case_id,
            case_event_id=step_id,
            kind=notice.kind,
            title=notice.title,
            body=notice.body,
            action_url=f"/?screen={screen}&caso={case_id}",  # the app's address; emails prefix the base URL
            dedup_key=dedup_key,
        )
    )
    if not created:
        return 0
    if email:
        NotificationDeliveryRepository(session).add_once(
            NotificationDelivery(notification_id=stored.id, channel="email", next_attempt_at=due)
        )
    return 1


def reader_screen(roles: Iterable[str]) -> str:
    """The web screen a reader opens a case on, by their case roles, in the web's role priority
    (``app/roles.ts``): any official role is the evaluador's, then the titular's, else the vecino's."""
    held = set(roles)
    if held - {"titular", "citizen"}:
        return "evaluador"
    return "titular" if "titular" in held else "vecino"


def compose(project: str, move: fsm.Transition, todo: Sequence[Action]) -> Notice:
    """The notice's Spanish title and body: the project, the state reached, and what to do next."""
    state = state_label(move.target)
    happened = (
        f"«{project}» pasó a: {state}.\n"
        f"Último paso: {event_label(move.event)} ({actor_label(move.actor)}; {move.legal_source})."
    )
    if todo:
        steps = "\n".join(f"- {event_label(a.event)} ({a.legal_source})" for a in todo)
        return Notice(
            "action_required",
            f"Te toca: {project} está en «{state}»",
            f"{happened}\n\nLo que puedes hacer ahora:\n{steps}",
        )
    return Notice("state_changed", f"{project}: {state}", happened)


def _dedupe(actions: Sequence[Action]) -> list[Action]:
    return list(dict.fromkeys(actions))


def _user_id(session: Session, sub: str | None) -> int | None:
    if sub is None:
        return None
    return session.scalar(select(col(AppUser.id)).where(col(AppUser.cognito_sub) == sub))


def project_name(session: Session, case: SeiaCase) -> str:
    if case.expediente_id is not None:
        return session.get_one(Expediente, case.expediente_id).name
    if case.project_id is not None:
        return session.get_one(Project, case.project_id).name
    return f"Caso {case.id}"
