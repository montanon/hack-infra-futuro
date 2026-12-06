"""HIF-20: the case service is the only writer of a case's state, through the generated kernel.

The protocol is HIF-96's (specs/case_writer): in one transaction, read the case, take the kernel
step, append the event with ``seq = version + 1``, then compare-and-set the case on its version. A
stale write changes nothing; a retried idempotency key returns the first outcome.
"""

import ast
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select, update
from sqlalchemy.orm import Session
from sqlmodel import col

from hif_db.models import CaseEvent, Expediente, Project, SeiaCase
from hif_db.repositories.cases import CaseRepository
from platform_api.services import cases
from platform_api.services import seia_fsm_gen as fsm

A, E, S = fsm.Actor, fsm.Event, fsm.State
ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture
def case(session: Session) -> SeiaCase:
    project = Project(key="seia:11", name="Synthetic")
    session.add(project)
    session.flush()
    expediente = Expediente(project_id=project.id, seia_id=11, name="Synthetic DIA")
    session.add(expediente)
    session.flush()
    return cases.open_case(session, expediente_id=expediente.id, mode="live", state=S.FILED)


def history(session: Session, case_id: int) -> list[CaseEvent]:
    return list(
        session.scalars(select(CaseEvent).where(col(CaseEvent.case_id) == case_id).order_by(col(CaseEvent.seq)))
    )


def test_a_legal_step_moves_the_case_and_logs_the_kernel_row(client: TestClient, case: SeiaCase) -> None:
    response = client.post(
        f"/api/cases/{case.id}/events", json={"event": "admit", "actor": "sea", "idempotency_key": "k1"}
    )

    assert response.status_code == 200
    body = response.json()
    assert body["state"] == "admitted"
    assert body["version"] == 1
    [step] = body["history"]
    assert (step["seq"], step["kind"], step["from_state"], step["to_state"]) == (1, "step", "filed", "admitted")
    assert step["legal_source"] == "RSEIA art. 31"
    assert step["kernel_sha256"] == fsm.KERNEL_SHA256


def test_a_wrong_actor_is_409_with_the_legal_reason_and_the_case_does_not_move(
    client: TestClient, session: Session, case: SeiaCase
) -> None:
    response = client.post(
        f"/api/cases/{case.id}/events", json={"event": "admit", "actor": "titular", "idempotency_key": "k1"}
    )

    assert response.status_code == 409
    assert response.json()["legal_source"] == "RSEIA art. 31"
    assert "only sea" in response.json()["reason"]
    session.refresh(case)
    assert (case.state, case.version) == (S.FILED, 0)
    assert history(session, case.id) == []


def test_an_event_with_no_rule_in_the_state_is_409(client: TestClient, case: SeiaCase) -> None:
    response = client.post(
        f"/api/cases/{case.id}/events", json={"event": "issue_ice", "actor": "sea", "idempotency_key": "k1"}
    )

    assert response.status_code == 409
    assert response.json()["legal_source"] is None


def test_the_clock_is_never_taken_from_a_request(client: TestClient, case: SeiaCase) -> None:
    response = client.post(
        f"/api/cases/{case.id}/events", json={"event": "becomes_firm", "actor": "clock", "idempotency_key": "k1"}
    )

    assert response.status_code == 422


def test_an_unknown_case_is_404(client: TestClient) -> None:
    response = client.post("/api/cases/999999/events", json={"event": "admit", "actor": "sea", "idempotency_key": "k"})

    assert response.status_code == 404


def test_a_retry_with_the_same_key_returns_the_first_outcome_once(
    client: TestClient, session: Session, case: SeiaCase
) -> None:
    payload = {"event": "admit", "actor": "sea", "idempotency_key": "same"}

    first = client.post(f"/api/cases/{case.id}/events", json=payload)
    again = client.post(f"/api/cases/{case.id}/events", json=payload)

    assert first.status_code == again.status_code == 200
    assert again.json()["version"] == 1
    assert len(history(session, case.id)) == 1


def test_the_log_is_append_only_and_gapless(client: TestClient, session: Session, case: SeiaCase) -> None:
    client.post(f"/api/cases/{case.id}/events", json={"event": "admit", "actor": "sea", "idempotency_key": "a"})
    client.post(f"/api/cases/{case.id}/events", json={"event": "close_pac", "actor": "sea", "idempotency_key": "b"})

    rows = history(session, case.id)
    assert [r.seq for r in rows] == [1, 2]
    assert [r.from_state for r in rows] == ["filed", "admitted"]


def test_a_stale_write_changes_nothing(session: Session, case: SeiaCase) -> None:
    repo = CaseRepository(session)

    assert repo.compare_and_set(case.id, expected_version=5, state=S.ADMITTED, kernel_sha256=fsm.KERNEL_SHA256) is False
    session.refresh(case)
    assert (case.state, case.version) == (S.FILED, 0)


def test_a_concurrent_writer_that_lost_the_race_is_a_conflict(session: Session, case: SeiaCase) -> None:
    def other_writer_wins() -> None:
        CaseRepository(session).compare_and_set(
            case.id, expected_version=0, state=S.INADMISSIBLE, kernel_sha256=fsm.KERNEL_SHA256
        )

    with pytest.raises(cases.StaleCaseError):
        cases.apply_event(session, case.id, E.ADMIT, A.SEA, idempotency_key="late", before_commit=other_writer_wins)
    assert history(session, case.id) == []


def test_get_returns_the_state_the_log_and_the_events_enabled_for_an_actor(client: TestClient, case: SeiaCase) -> None:
    response = client.get(f"/api/cases/{case.id}", params={"actor": "sea"})

    assert response.status_code == 200
    body = response.json()
    assert body["state"] == "filed"
    assert body["history"] == []
    enabled = {e["event"]: e for e in body["enabled"]}
    assert enabled["admit"]["to_state"] == "admitted"
    assert enabled["admit"]["missing_guards"] == []
    assert "file_dia" not in enabled


def test_only_the_case_service_writes_a_case_state() -> None:
    """Outside the service and its repository, no code assigns ``state`` on a case or calls the writers."""
    allowed = {
        ROOT / "apps/platform/api/platform_api/services/cases.py",
        ROOT / "packages/db/hif_db/repositories/cases.py",
    }
    offenders = []
    for path in [*ROOT.glob("apps/*/api/**/*.py"), *ROOT.glob("packages/db/hif_db/**/*.py")]:
        if path in allowed or path.name == "seia_fsm_gen.py":
            continue
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            assigns_state = isinstance(node, ast.Assign | ast.AugAssign | ast.AnnAssign) and any(
                isinstance(t, ast.Attribute) and t.attr == "state"
                for t in (node.targets if isinstance(node, ast.Assign) else [node.target])
            )
            calls_writer = (
                isinstance(node, ast.Call)
                and isinstance(node.func, ast.Attribute)
                and node.func.attr in {"compare_and_set", "add_case", "append_event"}
            )
            if assigns_state or calls_writer:
                offenders.append(f"{path.relative_to(ROOT)}:{getattr(node, 'lineno', 0)}")
    assert offenders == []


def test_every_stored_kernel_value_is_a_member_of_the_enums(session: Session, case: SeiaCase) -> None:
    cases.apply_event(session, case.id, E.ADMIT, A.SEA, idempotency_key="v")
    assert cases.unknown_kernel_values(session) == []

    session.execute(update(CaseEvent).where(col(CaseEvent.case_id) == case.id).values(event="not_an_event"))
    assert cases.unknown_kernel_values(session) == ["event 'not_an_event'"]
