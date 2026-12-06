"""Data access for cases and their history (design §5.5, ADR-0018).

Only the platform's case service calls the writers here (``add_case``, ``append_event``,
``compare_and_set``); a test in ``tests/platform/test_cases.py`` fails if anything else does. Kernel
values are text: this package cannot import the generated kernel, so the service converts at the edge.
"""

from collections.abc import Iterable, Sequence
from typing import Any, cast

from sqlalchemy import func, select, update
from sqlalchemy.engine import CursorResult
from sqlalchemy.orm import Session
from sqlmodel import col

from hif_db.models import CaseEvent, SeiaCase


class CaseRepository:
    def __init__(self, session: Session) -> None:
        self.session = session

    def get(self, case_id: int) -> SeiaCase | None:
        """The case as last committed: an object already in the session is reloaded, not reused."""
        return self.session.get(SeiaCase, case_id, populate_existing=True)

    def history(self, case_id: int) -> Sequence[CaseEvent]:
        return self.session.scalars(
            select(CaseEvent).where(col(CaseEvent.case_id) == case_id).order_by(col(CaseEvent.seq))
        ).all()

    def by_key(self, case_id: int, idempotency_key: str) -> CaseEvent | None:
        return self.session.scalars(
            select(CaseEvent).where(
                col(CaseEvent.case_id) == case_id, col(CaseEvent.idempotency_key) == idempotency_key
            )
        ).first()

    def add_case(self, case: SeiaCase) -> SeiaCase:
        self.session.add(case)
        self.session.flush()
        return case

    def append_event(self, event: CaseEvent) -> None:
        self.session.add(event)
        self.session.flush()

    def compare_and_set(
        self,
        case_id: int,
        *,
        expected_version: int,
        state: str,
        kernel_sha256: str,
        facts: Iterable[str] | None = None,
    ) -> bool:
        """Move the case to ``state`` and bump its version, only if its version is still the one read.
        ``facts``, when given, replace the case's standing facts (the step's sets and clears, HIF-168).
        False when another writer got there first: the caller rolls back its event."""
        values: dict[str, Any] = {"state": state, "version": expected_version + 1, "kernel_sha256": kernel_sha256}
        if facts is not None:
            values["facts"] = sorted(set(facts))
        statement = (
            update(SeiaCase)
            .where(col(SeiaCase.id) == case_id, col(SeiaCase.version) == expected_version)
            .values(**values, state_since=func.now())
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
