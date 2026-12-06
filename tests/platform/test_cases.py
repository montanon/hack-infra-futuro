"""HIF-20: the case service is the only writer of a case's state, through the generated kernel.

The protocol is HIF-96's (specs/case_writer): in one transaction, read the case, take the kernel
step, append the event with ``seq = version + 1``, then compare-and-set the case on its version. A
stale write changes nothing; a retried idempotency key returns the first outcome.
"""

import ast
from collections.abc import Iterator, Sequence
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import delete, insert, select
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session
from sqlmodel import col

from hif_db.models import CaseEvent, Expediente, Project, SeiaCase
from hif_db.repositories.cases import CaseRepository
from hif_db.service import DatabaseService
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
    client.post(f"/api/cases/{case.id}/events", json={"event": "issue_icsara", "actor": "sea", "idempotency_key": "b"})

    rows = history(session, case.id)
    assert [r.seq for r in rows] == [1, 2]
    assert [r.from_state for r in rows] == ["filed", "admitted"]


def test_a_stale_write_changes_nothing(session: Session, case: SeiaCase) -> None:
    repo = CaseRepository(session)

    assert repo.compare_and_set(case.id, expected_version=5, state=S.ADMITTED, kernel_sha256=fsm.KERNEL_SHA256) is False
    session.refresh(case)
    assert (case.state, case.version) == (S.FILED, 0)


def test_a_key_reused_for_another_step_is_409_and_takes_no_step(
    client: TestClient, session: Session, case: SeiaCase
) -> None:
    client.post(f"/api/cases/{case.id}/events", json={"event": "admit", "actor": "sea", "idempotency_key": "k"})

    response = client.post(
        f"/api/cases/{case.id}/events", json={"event": "close_pac", "actor": "sea", "idempotency_key": "k"}
    )

    assert response.status_code == 409
    assert "already used for admit" in response.json()["reason"]
    assert len(history(session, case.id)) == 1


@pytest.fixture
def db(engine: Engine) -> DatabaseService:
    """A real service: each transaction commits on its own connection, as concurrent requests do."""
    return DatabaseService(engine=engine)


@pytest.fixture
def committed_case(db: DatabaseService) -> Iterator[int]:
    with db.transaction() as s:
        project = Project(key="seia:race", name="Synthetic")
        s.add(project)
        s.flush()
        expediente = Expediente(project_id=project.id, seia_id=991, name="Synthetic race")
        s.add(expediente)
        s.flush()
        case_id = cases.open_case(s, expediente_id=expediente.id, mode="live", state=S.FILED).id
        ids = (project.id, expediente.id)
    try:
        yield case_id
    finally:
        with db.transaction() as s:
            # The log is append-only (HIF-106): removing this test's history is the privileged act
            # of skipping triggers for one transaction.
            s.connection().exec_driver_sql("SET LOCAL session_replication_role = replica")
            s.execute(delete(CaseEvent).where(col(CaseEvent.case_id) == case_id))
            s.execute(delete(SeiaCase).where(col(SeiaCase.id) == case_id))
            s.execute(delete(Expediente).where(col(Expediente.id) == ids[1]))
            s.execute(delete(Project).where(col(Project.id) == ids[0]))


def _other_writer_commits_first(monkeypatch: pytest.MonkeyPatch, db: DatabaseService, case_id: int, key: str) -> None:
    """Between this writer's read and its insert, another request commits ``admit`` with ``key``
    (HIF-96's interleaving: the insert then hits UNIQUE (case_id, seq), and maybe the key)."""
    append = CaseRepository.append_event

    def race(self: CaseRepository, event: CaseEvent) -> None:
        monkeypatch.setattr(CaseRepository, "append_event", append)
        with db.transaction() as other:
            cases.apply_event(other, case_id, E.ADMIT, A.SEA, idempotency_key=key)
        append(self, event)

    monkeypatch.setattr(CaseRepository, "append_event", race)


def test_a_writer_that_lost_the_race_is_a_conflict_and_writes_nothing(
    monkeypatch: pytest.MonkeyPatch, db: DatabaseService, committed_case: int
) -> None:
    _other_writer_commits_first(monkeypatch, db, committed_case, key="theirs")

    with pytest.raises(cases.StaleCaseError), db.transaction() as mine:
        cases.apply_event(mine, committed_case, E.ADMIT, A.SEA, idempotency_key="mine")

    with db.read() as s:
        assert [(e.seq, e.idempotency_key) for e in history(s, committed_case)] == [(1, "theirs")]
        assert cases.get_case(s, committed_case).version == 1


def test_a_retry_racing_its_first_attempt_returns_the_committed_outcome(
    monkeypatch: pytest.MonkeyPatch, db: DatabaseService, committed_case: int
) -> None:
    _other_writer_commits_first(monkeypatch, db, committed_case, key="same")

    with db.transaction() as mine:
        case = cases.apply_event(mine, committed_case, E.ADMIT, A.SEA, idempotency_key="same")
        assert (case.state, case.version) == (S.ADMITTED, 1)

    with db.read() as s:
        assert len(history(s, committed_case)) == 1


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


def _assigned(targets: Sequence[ast.expr]) -> list[ast.expr]:
    """The names an assignment binds: its targets, and the elements of tuple or list targets,
    but not the objects a target hangs off (in ``app.state.x = 1`` only ``.x`` is written)."""
    out: list[ast.expr] = []
    for target in targets:
        inner = target.value if isinstance(target, ast.Starred) else target
        if isinstance(inner, ast.Tuple | ast.List):
            out.extend(_assigned(inner.elts))
        else:
            out.append(inner)
    return out


def _writes_state(node: ast.AST) -> bool:
    """Assigning ``.state`` (also inside a tuple target), ``setattr(x, "state", ...)``, a
    ``state=`` keyword to ``.values(...)`` or ``SeiaCase(...)``, or calling a case writer."""
    if isinstance(node, ast.Assign | ast.AugAssign | ast.AnnAssign):
        targets = node.targets if isinstance(node, ast.Assign) else [node.target]
        return any(isinstance(t, ast.Attribute) and t.attr == "state" for t in _assigned(targets))
    if not isinstance(node, ast.Call):
        return False
    name = node.func.attr if isinstance(node.func, ast.Attribute) else getattr(node.func, "id", "")
    if name in {"compare_and_set", "add_case", "append_event"}:
        return True
    if name == "setattr" and len(node.args) > 1:
        return isinstance(node.args[1], ast.Constant) and node.args[1].value == "state"
    return name in {"values", "SeiaCase"} and any(k.arg == "state" for k in node.keywords)


def test_only_the_case_service_writes_a_case_state() -> None:
    """Outside the service and its repository, no code writes ``state`` on a case or calls the writers."""
    allowed = {
        ROOT / "apps/platform/api/platform_api/services/cases.py",
        ROOT / "packages/db/hif_db/repositories/cases.py",
    }
    sources = [*ROOT.glob("apps/*/api/**/*.py"), *ROOT.glob("packages/**/*.py"), *ROOT.glob("scripts/**/*.py")]
    offenders = [
        f"{path.relative_to(ROOT)}:{getattr(node, 'lineno', 0)}"
        for path in sources
        if path not in allowed and path.name != "seia_fsm_gen.py"
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8")))
        if _writes_state(node)
    ]
    assert offenders == []


def test_the_structural_check_sees_each_way_of_writing_state() -> None:
    writes = [
        "case.state = 'x'",
        "case.state, n = 'x', 1",
        "setattr(case, 'state', 'x')",
        "update(SeiaCase).values(state='x')",
        "SeiaCase(state='x')",
        "repo.compare_and_set(1, expected_version=0, state='x', kernel_sha256='h')",
    ]
    assert all(any(_writes_state(n) for n in ast.walk(ast.parse(w))) for w in writes)
    reads = [
        "state = case.state",
        # FastAPI's app.state (HIF-109): writing an attribute *of* a `.state` is not writing it.
        "app.state.velum_client = client",
        "request.app.state.x, y = 1, 2",
    ]
    assert not any(_writes_state(n) for r in reads for n in ast.walk(ast.parse(r)))


def test_every_stored_kernel_value_is_a_member_of_the_enums(session: Session, case: SeiaCase) -> None:
    cases.apply_event(session, case.id, E.ADMIT, A.SEA, idempotency_key="v")
    assert cases.unknown_kernel_values(session) == []

    # The log is append-only (HIF-106), so a value from an older kernel arrives as a new row.
    session.execute(
        insert(CaseEvent).values(
            case_id=case.id,
            seq=2,
            kind="step",
            event="not_an_event",
            actor="sea",
            from_state="admitted",
            to_state="admitted",
            guards=[],
            inferred=False,
            legal_source="none",
            kernel_sha256=fsm.KERNEL_SHA256,
            idempotency_key="old",
        )
    )
    assert cases.unknown_kernel_values(session) == ["event 'not_an_event'"]


@pytest.mark.parametrize(
    ("method", "path"),
    [
        ("get", "/api/cases/99999999999999999999"),
        ("post", "/api/cases/99999999999999999999/events"),
        ("get", "/api/cases/99999999999999999999/follow"),
        ("put", "/api/cases/99999999999999999999/follow"),
        ("delete", "/api/cases/99999999999999999999/follow"),
    ],
)
def test_a_case_id_past_bigint_is_422_not_500(client: TestClient, method: str, path: str) -> None:
    body = {"event": "issue_icsara", "actor": "sea", "idempotency_key": "k-1"} if method == "post" else None
    response = client.request(method, path, json=body)
    assert response.status_code == 422, response.text
