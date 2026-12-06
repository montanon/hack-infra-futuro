"""Data access for cases and their history (design §5.5, ADR-0018).

Only the platform's case service calls the writers here (``add_case``, ``append_event``,
``compare_and_set``); a test in ``tests/platform/test_cases.py`` fails if anything else does. Kernel
values are text: this package cannot import the generated kernel, so the service converts at the edge.
"""

from collections.abc import Collection, Sequence
from dataclasses import dataclass
from typing import Any, cast

from sqlalchemy import exists, func, select, update
from sqlalchemy.engine import CursorResult
from sqlalchemy.orm import Session
from sqlmodel import col

from hif_db.models import CaseEvent, Expediente, Project, SeiaCase


@dataclass(frozen=True)
class CaseListing:
    """A case with the project it belongs to: its own, or its expediente's."""

    case: SeiaCase
    project_id: int
    project_name: str
    seia_id: int | None  # the expediente's e-SEIA id; none for a case owned by a project
    has_steps: bool  # at least one kernel step recorded (assumption and rejection rows are not steps)


class CaseRepository:
    def __init__(self, session: Session) -> None:
        self.session = session

    def get(self, case_id: int) -> SeiaCase | None:
        """The case as last committed: an object already in the session is reloaded, not reused."""
        return self.session.get(SeiaCase, case_id, populate_existing=True)

    def get_for_share(self, case_id: int) -> SeiaCase | None:
        """The case, share-locked (``FOR SHARE``) until the caller's transaction ends: a step's
        compare-and-set (an UPDATE of this row) waits for it, and it waits for a step in flight."""
        return self.session.get(SeiaCase, case_id, populate_existing=True, with_for_update={"read": True})

    def history(self, case_id: int) -> Sequence[CaseEvent]:
        return self.session.scalars(
            select(CaseEvent).where(col(CaseEvent.case_id) == case_id).order_by(col(CaseEvent.seq))
        ).all()

    def histories(self, case_ids: Collection[int]) -> dict[int, list[CaseEvent]]:
        """Each of these cases' history, in one query; a case with no rows is absent."""
        found: dict[int, list[CaseEvent]] = {}
        if not case_ids:
            return found
        rows = self.session.scalars(
            select(CaseEvent)
            .where(col(CaseEvent.case_id).in_(case_ids))
            .order_by(col(CaseEvent.case_id), col(CaseEvent.seq))
        )
        for case_event in rows:
            found.setdefault(case_event.case_id, []).append(case_event)
        return found

    def listing(
        self,
        *,
        states: Collection[str] | None,
        limit: int,
        seia_id: int | None = None,
        project_id: int | None = None,
        mode: str | None = None,
    ) -> list[CaseListing]:
        """Cases newest step first: whose state is in ``states`` (any when None), and of the
        expediente ``seia_id``, the project ``project_id`` and ``mode`` when given."""
        owner = func.coalesce(col(SeiaCase.project_id), col(Expediente.project_id))
        has_steps = (
            exists().where(col(CaseEvent.case_id) == col(SeiaCase.id), col(CaseEvent.kind) == "step").label("has_steps")
        )
        statement = (
            select(SeiaCase, col(Project.id), col(Project.name), col(Expediente.seia_id), has_steps)
            .outerjoin(Expediente, col(Expediente.id) == col(SeiaCase.expediente_id))
            .join(Project, col(Project.id) == owner)
            .order_by(col(SeiaCase.state_since).desc(), col(SeiaCase.id).desc())
            .limit(limit)
        )
        if states is not None:
            statement = statement.where(col(SeiaCase.state).in_(states))
        if seia_id is not None:
            statement = statement.where(col(Expediente.seia_id) == seia_id)
        if project_id is not None:
            statement = statement.where(col(Project.id) == project_id)
        if mode is not None:
            statement = statement.where(col(SeiaCase.mode) == mode)
        return [
            CaseListing(case=case, project_id=pid, project_name=name, seia_id=seia_id, has_steps=steps)
            for case, pid, name, seia_id, steps in self.session.execute(statement)
        ]

    def first_for_expediente(self, expediente_id: int, mode: str) -> SeiaCase | None:
        return self.session.scalars(
            select(SeiaCase)
            .where(col(SeiaCase.expediente_id) == expediente_id, col(SeiaCase.mode) == mode)
            .order_by(col(SeiaCase.id))
        ).first()

    def by_key(self, case_id: int, idempotency_key: str) -> CaseEvent | None:
        return self.session.scalars(
            select(CaseEvent).where(
                col(CaseEvent.case_id) == case_id, col(CaseEvent.idempotency_key) == idempotency_key
            )
        ).first()

    def serialize_on(self, key: str) -> None:
        """Hold a transaction-level advisory lock on ``key`` until the caller's transaction ends: a second
        request with the same key waits here, then reads what the first committed."""
        self.session.execute(select(func.pg_advisory_xact_lock(func.hashtext(key))))

    def opened_with(self, assumption_key: str) -> SeiaCase | None:
        """The case whose assumption row (seq 1) carries this idempotency key, if one was opened with it."""
        return self.session.scalars(
            select(SeiaCase)
            .join(CaseEvent, col(CaseEvent.case_id) == col(SeiaCase.id))
            .where(col(CaseEvent.kind) == "assumption", col(CaseEvent.idempotency_key) == assumption_key)
            .order_by(col(SeiaCase.id))
        ).first()

    def add_case(self, case: SeiaCase) -> SeiaCase:
        self.session.add(case)
        self.session.flush()
        return case

    def append_event(self, event: CaseEvent) -> None:
        self.session.add(event)
        self.session.flush()

    def compare_and_set(self, case_id: int, *, expected_version: int, state: str, kernel_sha256: str) -> bool:
        """Move the case to ``state`` and bump its version, only if its version is still the one read.
        False when another writer got there first: the caller rolls back its event."""
        statement = (
            update(SeiaCase)
            .where(col(SeiaCase.id) == case_id, col(SeiaCase.version) == expected_version)
            .values(state=state, version=expected_version + 1, kernel_sha256=kernel_sha256, state_since=func.now())
        )
        result = cast("CursorResult[Any]", self.session.execute(statement))
        return result.rowcount == 1

    def stored_kernel_values(self) -> dict[str, set[str]]:
        """Every distinct state, event and actor value stored, by kind, for the start-up check."""
        states = set(self.session.scalars(select(col(SeiaCase.state)).distinct()))
        states |= set(self.session.scalars(select(col(CaseEvent.from_state)).distinct()))
        states |= {s for s in self.session.scalars(select(col(CaseEvent.to_state)).distinct()) if s is not None}
        events = {e for e in self.session.scalars(select(col(CaseEvent.event)).distinct()) if e is not None}
        actors = {a for a in self.session.scalars(select(col(CaseEvent.actor)).distinct()) if a is not None}
        return {"state": states, "event": events, "actor": actors}
