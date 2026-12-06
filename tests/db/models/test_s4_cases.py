"""S4 (HIF-62): cases and their history. Every key and CHECK rejects a bad row on real Postgres, a
compare-and-set on (state, version) updates no row when stale, and every kernel value stored is a member
of the generated enums (ADR-0018). No names of people."""

from typing import Any

import pytest
from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from sqlmodel import SQLModel, col

from hif_db.models import CaseEvent, Expediente, Project, SeiaCase
from platform_api.services.seia_fsm_gen import Actor, Event, State

KERNEL = "a" * 64
FIRST_EVENT = next(iter(Event))


def rejects(session: Session, *rows: SQLModel) -> None:
    savepoint = session.begin_nested()
    session.add_all(rows)
    with pytest.raises(IntegrityError):
        session.flush()
    savepoint.rollback()


@pytest.fixture
def expediente(session: Session) -> Expediente:
    project = Project(key="seia:7", name="Synthetic")
    session.add(project)
    session.flush()
    e = Expediente(project_id=project.id, seia_id=7, name="Synthetic DIA")
    session.add(e)
    session.flush()
    return e


@pytest.fixture
def case(session: Session, expediente: Expediente) -> SeiaCase:
    c = SeiaCase(expediente_id=expediente.id, mode="replay", state=State.IDEA, kernel_sha256=KERNEL)
    session.add(c)
    session.flush()
    return c


def event(case: SeiaCase, seq: int, **kw: Any) -> CaseEvent:
    values: dict[str, Any] = {
        "case_id": case.id,
        "seq": seq,
        "kind": "step",
        "event": FIRST_EVENT,
        "actor": Actor.TITULAR,
        "from_state": State.IDEA,
        "to_state": State.IDEA,
        "legal_source": "RSEIA art. 26",
        "kernel_sha256": KERNEL,
        "idempotency_key": f"k{seq}",
    } | kw
    return CaseEvent(**values)


def test_a_case_has_one_owner_and_needs_an_expediente_unless_simulated(
    session: Session, expediente: Expediente
) -> None:
    common: dict[str, Any] = {"state": State.IDEA, "kernel_sha256": KERNEL}
    rejects(session, SeiaCase(mode="replay", **common))
    rejects(session, SeiaCase(expediente_id=expediente.id, project_id=expediente.project_id, mode="live", **common))
    rejects(session, SeiaCase(project_id=expediente.project_id, mode="live", **common))  # live needs an expediente
    rejects(session, SeiaCase(expediente_id=expediente.id, mode="dream", **common))
    rejects(session, SeiaCase(expediente_id=expediente.id, mode="live", state=State.IDEA, kernel_sha256="nope"))
    session.add(SeiaCase(project_id=expediente.project_id, mode="simulation", **common))
    session.flush()


def test_one_current_case_per_expediente(session: Session, expediente: Expediente) -> None:
    common: dict[str, Any] = {"expediente_id": expediente.id, "state": State.IDEA, "kernel_sha256": KERNEL}
    session.add_all([SeiaCase(mode="live", current=True, **common), SeiaCase(mode="replay", **common)])
    session.flush()
    rejects(session, SeiaCase(mode="replay", current=True, **common))


def test_event_keys(session: Session, case: SeiaCase, expediente: Expediente) -> None:
    session.add(event(case, 1))
    session.flush()
    rejects(session, event(case, 1, idempotency_key="other"))  # seq is unique per case
    rejects(session, event(case, 2, idempotency_key="k1"))  # so is the idempotency key
    rejects(session, event(case, 0, idempotency_key="k0"))  # seq starts at 1
    other = SeiaCase(expediente_id=expediente.id, mode="replay", state=State.IDEA, kernel_sha256=KERNEL)
    session.add(other)
    session.flush()
    session.add(event(other, 1))  # a re-run replay is a new case with its own keys
    session.flush()


@pytest.mark.parametrize(
    "kw",
    [
        {"kind": "transition"},
        {"to_state": None},  # a step moves the state
        {"kind": "rejection"},  # a rejection does not move it, and states its reason
        {"kind": "rejection", "to_state": None},  # no reason
        {"kind": "assumption"},  # an assumption is not a kernel event: no event, no actor
        {"kind": "assumption", "event": None},  # still an actor
        {"rejection_reason": "why"},  # a reason only on a rejection
        {"legal_source": None},  # a step cites its rule
        {"kind": "rejection", "to_state": None, "rejection_reason": "no rule", "inferred": True},
        {"kernel_sha256": "x"},
    ],
    ids=[
        "kind",
        "step-no-target",
        "rejection-with-target",
        "rejection-no-reason",
        "assumption-with-event",
        "assumption-with-actor",
        "reason-on-step",
        "step-no-rule",
        "inferred-rejection",
        "sha",
    ],
)
def test_event_kind_rules(session: Session, case: SeiaCase, kw: dict[str, Any]) -> None:
    rejects(session, event(case, 1, **kw))


def test_each_kind_has_a_valid_shape(session: Session, case: SeiaCase) -> None:
    session.add_all(
        [
            event(case, 1, inferred=True),
            event(case, 2, kind="rejection", to_state=None, rejection_reason="no rule", legal_source=None),
            event(case, 3, kind="assumption", event=None, actor=None, legal_source="data begin in evaluation"),
        ]
    )
    session.flush()


def test_a_stale_write_updates_no_row(session: Session, case: SeiaCase) -> None:
    def compare_and_set(expected_version: int, expected_state: str, target: str) -> int:
        result = session.execute(
            update(SeiaCase)
            .where(col(SeiaCase.id) == case.id)
            .where(col(SeiaCase.version) == expected_version)
            .where(col(SeiaCase.state) == expected_state)
            .values(state=target, version=expected_version + 1)
        )
        return int(result.rowcount)  # type: ignore[attr-defined]  # CursorResult of an UPDATE has rowcount

    target = next(s for s in State if s != State.IDEA)
    assert compare_and_set(0, State.IDEA, target) == 1
    assert compare_and_set(0, State.IDEA, target) == 0  # same expected version: stale
    assert compare_and_set(1, State.IDEA, target) == 0  # right version, wrong state: stale


def _stored_kernel_values(session: Session) -> dict[str, set[str]]:
    """What the platform's start-up check reads: kernel values on cases and on step rows only."""
    steps = col(CaseEvent.kind) == "step"
    states = set(session.scalars(select(col(SeiaCase.state))))
    states |= set(session.scalars(select(col(CaseEvent.from_state)).where(steps)))
    states |= {s for s in session.scalars(select(col(CaseEvent.to_state)).where(steps)) if s is not None}
    return {
        "state": states,
        "event": set(session.scalars(select(col(CaseEvent.event)).where(col(CaseEvent.kind) == "step"))),
        "actor": set(session.scalars(select(col(CaseEvent.actor)).where(col(CaseEvent.kind) == "step"))),
    }


def test_every_stored_kernel_value_is_in_the_generated_enums(session: Session, case: SeiaCase) -> None:
    session.add_all(
        [
            event(case, 1),
            event(case, 2, kind="assumption", event=None, actor=None, legal_source="assumed entry"),
        ]
    )
    session.flush()
    stored = _stored_kernel_values(session)
    assert stored["state"] <= {s.value for s in State}
    assert stored["event"] <= {e.value for e in Event}
    assert stored["actor"] <= {a.value for a in Actor}


def test_the_contract_catches_an_unknown_value(session: Session, case: SeiaCase) -> None:
    session.add(event(case, 1, event="teleport"))
    session.flush()
    assert not _stored_kernel_values(session)["event"] <= {e.value for e in Event}
