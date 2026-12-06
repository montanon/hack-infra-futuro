"""A project registered on the platform (HIF-40): its project, its platform expediente and its live case.

The project's natural key is ``plataforma:<key>``, where the key is the caller's registration key as the
service derives it (never the client's text: ``project.key`` is public map data), so a retried registration
finds the first one. Repositories only flush: the caller's transaction commits.
"""

from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from sqlmodel import col

from hif_db.models import AppUser, Expediente, OrganizationMember, Project, SeiaCase

KEY_PREFIX = "plataforma:"
UNIQUE_VIOLATION = "23505"


@dataclass(frozen=True, slots=True)
class Registered:
    project: Project
    expediente: Expediente
    case: SeiaCase


class Registrations:
    def __init__(self, session: Session) -> None:
        self.session = session

    def find(self, idempotency_key: str) -> Registered | None:
        """The registration made with this key, if it went through."""
        row = self.session.execute(
            select(Project, Expediente, SeiaCase)
            .join(Expediente, col(Expediente.project_id) == col(Project.id))
            .join(SeiaCase, col(SeiaCase.expediente_id) == col(Expediente.id))
            .where(col(Project.key) == KEY_PREFIX + idempotency_key, col(Expediente.origin) == "platform")
            .order_by(col(SeiaCase.id))
        ).first()
        return None if row is None else Registered(row[0], row[1], row[2])

    def sole_organization(self, cognito_sub: str) -> int | None:
        """The organisation the user acts for, when they belong to exactly one; never a guess between several."""
        found = list(
            self.session.scalars(
                select(col(OrganizationMember.organization_id))
                .join(AppUser, col(AppUser.id) == col(OrganizationMember.user_id))
                .where(col(AppUser.cognito_sub) == cognito_sub)
                .distinct()
                .limit(2)
            )
        )
        return found[0] if len(found) == 1 else None

    def add(
        self, idempotency_key: str, *, name: str, instrument: str, titular_id: int | None
    ) -> tuple[Project, Expediente] | None:
        """The project and its platform expediente; ``None`` when a concurrent registration with the same
        key won the race (the caller reads that one with ``find``)."""
        try:
            with self.session.begin_nested():
                project = Project(key=KEY_PREFIX + idempotency_key, name=name)
                self.session.add(project)
                self.session.flush()
                expediente = Expediente(
                    project_id=project.id, origin="platform", name=name, instrument=instrument, titular_id=titular_id
                )
                self.session.add(expediente)
                self.session.flush()
        except IntegrityError as exc:
            if getattr(exc.orig, "sqlstate", None) != UNIQUE_VIOLATION:
                raise  # a broken row, not a lost race
            return None
        return project, expediente
