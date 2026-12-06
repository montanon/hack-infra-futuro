"""The fan-out (ADR-0028): each accepted kernel step writes its notices and email deliveries in the
step's own transaction, so a step that rolls back leaves no notice and a kept step always has them.

Who hears: the case's audience (``CaseAudienceQueries``). A user whose roles have an enabled event
in the new state gets ``action_required`` with those events; everyone else gets ``state_changed``.
One notice per user per step; the user who fired the step gets none; ``replay`` cases get none.
"""

from collections.abc import Mapping, Sequence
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
    actions: Mapping[str, Sequence[Action]],
    triggered_by: str | None = None,
    now: datetime | None = None,
) -> int:
    """Write the step's notices and their email deliveries; returns how many notices it wrote.

    ``actions`` maps a kernel role to what it may do in the new state; ``triggered_by`` is the
    Cognito ``sub`` of the user who fired the step, when a person did. ``step`` is the logged row,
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
    project = _project_name(session, case)
    due = now or datetime.now(UTC)
    notices, deliveries = NotificationRepository(session), NotificationDeliveryRepository(session)
    written = 0
    for user_id, roles in by_user.items():
        todo = _dedupe([a for m in roles for a in actions.get(m.role, ())])
        notice = compose(project, move, todo)
        stored, created = notices.add_once(
            Notification(
                user_id=user_id,
                case_id=case.id,
                case_event_id=step.id,
                kind=notice.kind,
                title=notice.title,
                body=notice.body,
                action_url=f"/casos/{case.id}",
                dedup_key=f"case:{case.id}:seq:{step.seq}:{notice.kind}",
            )
        )
        if not created:
            continue
        written += 1
        if not roles[0].email_opt_out:
            deliveries.add_once(NotificationDelivery(notification_id=stored.id, channel="email", next_attempt_at=due))
    return written


def compose(project: str, move: fsm.Transition, todo: Sequence[Action]) -> Notice:
    """The notice's Spanish title and body: the project, the state reached, and what to do next."""
    state = state_label(move.target)
    what = f"{event_label(move.event).capitalize()}, por {actor_label(move.actor)}"
    happened = f"«{project}» pasó a: {state}.\n{what} ({move.legal_source})."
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


def _project_name(session: Session, case: SeiaCase) -> str:
    if case.expediente_id is not None:
        return session.get_one(Expediente, case.expediente_id).name
    if case.project_id is not None:
        return session.get_one(Project, case.project_id).name
    return f"Caso {case.id}"
