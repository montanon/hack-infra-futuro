"""HIF-106: Postgres itself refuses a case state change that has no kernel event row (ADR-0018).

The app's code is held to the rule by an import contract and a structural test; these triggers hold
everything else to it (scripts, migrations, a raw SQL session). A state change must bump the version
by one and match the event row this transaction inserted at that seq; ``case_event`` is append-only.
"""

import pytest
from sqlalchemy import delete, select, update
from sqlalchemy.exc import DBAPIError
from sqlalchemy.orm import Session
from sqlmodel import col

from hif_db.models import CaseEvent, Expediente, Project, SeiaCase

SHA = "a" * 64


@pytest.fixture
def case_id(session: Session) -> int:
    project = Project(key="seia:trigger", name="Synthetic")
    session.add(project)
    session.flush()
    expediente = Expediente(project_id=project.id, seia_id=992, name="Synthetic trigger")
    session.add(expediente)
    session.flush()
    case = SeiaCase(expediente_id=expediente.id, mode="live", state="filed", facts=[], kernel_sha256=SHA)
    session.add(case)
    session.flush()
    assert case.id is not None
    return case.id


def _event(
    case_id: int, seq: int, from_state: str, to_state: str | None, *, kind: str = "step", sha: str = SHA
) -> CaseEvent:
    return CaseEvent(
        case_id=case_id,
        seq=seq,
        kind=kind,
        event="admit",
        actor="sea",
        from_state=from_state,
        to_state=to_state,
        guards=[],
        inferred=False,
        legal_source="RSEIA art. 31",
        rejection_reason="refused" if kind == "rejection" else None,
        kernel_sha256=sha,
        idempotency_key=f"k{seq}",
    )


def _move(session: Session, case_id: int, *, state: str, version: int) -> None:
    """A direct write, bypassing the case service, as a script or a SQL session would."""
    session.execute(update(SeiaCase).where(col(SeiaCase.id) == case_id).values(state=state, version=version))


def _refused(session: Session, case_id: int, *, state: str, version: int, match: str) -> None:
    with pytest.raises(DBAPIError, match=match), session.begin_nested():
        _move(session, case_id, state=state, version=version)


def test_a_raw_state_update_is_refused(session: Session, case_id: int) -> None:
    _refused(session, case_id, state="admitted", version=0, match="version must grow by 1")


def test_a_version_bump_without_its_event_row_is_refused(session: Session, case_id: int) -> None:
    _refused(session, case_id, state="admitted", version=1, match="no kernel event")


def test_an_event_row_from_another_state_is_refused(session: Session, case_id: int) -> None:
    session.add(_event(case_id, 1, from_state="admitted", to_state="awaiting_adenda"))
    session.flush()

    _refused(session, case_id, state="awaiting_adenda", version=1, match="no kernel event")


def test_an_event_row_from_another_kernel_is_refused(session: Session, case_id: int) -> None:
    session.add(_event(case_id, 1, from_state="filed", to_state="admitted", sha="b" * 64))
    session.flush()

    _refused(session, case_id, state="admitted", version=1, match="no kernel event")


def test_a_version_must_grow_by_exactly_one(session: Session, case_id: int) -> None:
    session.add(_event(case_id, 1, from_state="filed", to_state="admitted"))
    session.add(_event(case_id, 2, from_state="admitted", to_state=None, kind="rejection"))
    session.flush()

    _refused(session, case_id, state="admitted", version=2, match="version must grow by 1")


def test_a_version_bump_that_keeps_the_state_still_needs_its_row(session: Session, case_id: int) -> None:
    _refused(session, case_id, state="filed", version=1, match="no kernel event")


def test_the_kernel_path_passes_a_step_and_a_rejection(session: Session, case_id: int) -> None:
    session.add(_event(case_id, 1, from_state="filed", to_state="admitted"))
    session.flush()
    _move(session, case_id, state="admitted", version=1)

    session.add(_event(case_id, 2, from_state="admitted", to_state=None, kind="rejection"))
    session.flush()
    _move(session, case_id, state="admitted", version=2)

    row = session.execute(select(col(SeiaCase.state), col(SeiaCase.version)).where(col(SeiaCase.id) == case_id)).one()
    assert tuple(row) == ("admitted", 2)


def test_other_columns_still_change_freely(session: Session, case_id: int) -> None:
    session.execute(update(SeiaCase).where(col(SeiaCase.id) == case_id).values(facts=["pac_due"]))


def test_the_event_log_is_append_only(session: Session, case_id: int) -> None:
    session.add(_event(case_id, 1, from_state="filed", to_state="admitted"))
    session.flush()

    with pytest.raises(DBAPIError, match="append-only: UPDATE"), session.begin_nested():
        session.execute(update(CaseEvent).where(col(CaseEvent.case_id) == case_id).values(to_state="withdrawn"))
    with pytest.raises(DBAPIError, match="append-only: DELETE"), session.begin_nested():
        session.execute(delete(CaseEvent).where(col(CaseEvent.case_id) == case_id))
    with pytest.raises(DBAPIError, match="append-only: TRUNCATE"), session.begin_nested():
        session.connection().exec_driver_sql("TRUNCATE case_event CASCADE")
