"""HIF-139: ``GET /api/cases``, a role's case list, newest step first."""

from datetime import UTC, datetime

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import update
from sqlalchemy.orm import Session
from sqlmodel import col

from hif_db.models import Expediente, Project, SeiaCase
from platform_api.services import cases
from platform_api.services import seia_fsm_gen as fsm

S = fsm.State


def _expediente_case(session: Session, seia_id: int, state: fsm.State, at: datetime) -> SeiaCase:
    project = Project(key=f"seia:{seia_id}", name=f"Proyecto {seia_id}")
    session.add(project)
    session.flush()
    expediente = Expediente(project_id=project.id, seia_id=seia_id, name=f"DIA {seia_id}")
    session.add(expediente)
    session.flush()
    case = cases.open_case(session, expediente_id=expediente.id, mode="live", state=state)
    _entered_state_at(session, case, at)
    return case


def _entered_state_at(session: Session, case: SeiaCase, at: datetime) -> None:
    session.execute(update(SeiaCase).where(col(SeiaCase.id) == case.id).values(state_since=at))
    session.flush()


@pytest.fixture
def three_cases(session: Session) -> dict[str, SeiaCase]:
    older = _expediente_case(session, 9101, S.FILED, datetime(2026, 1, 1, tzinfo=UTC))
    newer = _expediente_case(session, 9102, S.FILED, datetime(2026, 3, 1, tzinfo=UTC))
    draft_project = Project(key="draft:hif-139-test", name="Borrador")
    session.add(draft_project)
    session.flush()
    draft = cases.open_case(session, project_id=draft_project.id, mode="simulation", state=S.IDEA)
    _entered_state_at(session, draft, datetime(2026, 2, 1, tzinfo=UTC))
    return {"older": older, "newer": newer, "draft": draft}


def test_lists_every_case_newest_step_first_with_its_project(
    client: TestClient, three_cases: dict[str, SeiaCase]
) -> None:
    response = client.get("/api/cases", params={"limit": cases.MAX_PAGE})

    assert response.status_code == 200
    rows = response.json()
    ids = [r["id"] for r in rows]
    expected = [three_cases[k].id for k in ("newer", "draft", "older")]
    assert [i for i in ids if i in expected] == expected
    newer = next(r for r in rows if r["id"] == three_cases["newer"].id)
    assert newer["project"]["name"] == "Proyecto 9102"
    assert (newer["state"], newer["mode"], newer["version"], newer["seia_id"]) == ("filed", "live", 0, 9102)
    assert newer["last_step_at"].startswith("2026-03-01")
    draft = next(r for r in rows if r["id"] == three_cases["draft"].id)
    assert (draft["project"]["name"], draft["seia_id"], draft["mode"]) == ("Borrador", None, "simulation")


def test_an_actor_sees_only_the_cases_waiting_on_it(client: TestClient, three_cases: dict[str, SeiaCase]) -> None:
    # The SEA admits or rejects a filed case (RSEIA art. 31); it has no rule from a pre-filing idea.
    page: dict[str, str | int] = {"actor": "sea", "limit": cases.MAX_PAGE}
    sea = [r["id"] for r in client.get("/api/cases", params=page).json()]
    assert three_cases["newer"].id in sea
    assert three_cases["older"].id in sea
    assert three_cases["draft"].id not in sea
    waiting_states = {row.source.value for row in fsm.TABLE if row.actor is fsm.Actor.SEA}
    assert {r["state"] for r in client.get("/api/cases", params=page).json()} <= waiting_states


def test_seia_id_and_mode_find_one_expedientes_cases(client: TestClient, three_cases: dict[str, SeiaCase]) -> None:
    by_expediente = client.get("/api/cases", params={"seia_id": 9102}).json()
    assert [r["id"] for r in by_expediente] == [three_cases["newer"].id]
    assert client.get("/api/cases", params={"seia_id": 9102, "mode": "replay"}).json() == []
    simulations = client.get("/api/cases", params={"mode": "simulation", "limit": cases.MAX_PAGE}).json()
    assert three_cases["draft"].id in [r["id"] for r in simulations]
    assert {r["mode"] for r in simulations} == {"simulation"}
    by_project = client.get("/api/cases", params={"project_id": by_expediente[0]["project"]["id"]}).json()
    assert [r["id"] for r in by_project] == [three_cases["newer"].id]


def test_get_case_says_its_mode(client: TestClient, three_cases: dict[str, SeiaCase]) -> None:
    assert client.get(f"/api/cases/{three_cases['draft'].id}").json()["mode"] == "simulation"


def test_limit_caps_the_page(client: TestClient, three_cases: dict[str, SeiaCase]) -> None:
    rows = client.get("/api/cases", params={"limit": 1}).json()
    assert len(rows) == 1


def test_no_cases_is_an_empty_list(
    client: TestClient, monkeypatch: pytest.MonkeyPatch, three_cases: dict[str, SeiaCase]
) -> None:
    # A kernel that gives the actor no rule anywhere: no case can wait on it, whatever the database holds.
    monkeypatch.setattr(fsm, "TABLE", ())
    response = client.get("/api/cases", params={"actor": "court"})
    assert response.status_code == 200
    assert response.json() == []


@pytest.mark.parametrize(
    "params",
    [
        {"limit": 0},
        {"limit": cases.MAX_PAGE + 1},
        {"actor": "vecino"},
        {"mode": "import"},
        {"seia_id": 0},
        {"project_id": 0},
    ],
)
def test_a_bad_limit_or_unknown_actor_is_422(client: TestClient, params: dict[str, str | int]) -> None:
    assert client.get("/api/cases", params=params).status_code == 422


def test_a_replay_case_with_no_steps_is_marked_imported(
    client: TestClient, session: Session, three_cases: dict[str, SeiaCase]
) -> None:
    project = Project(key="seia:9103", name="Proyecto 9103")
    session.add(project)
    session.flush()
    expediente = Expediente(project_id=project.id, seia_id=9103, name="EIA 9103")
    session.add(expediente)
    session.flush()
    snapshot = cases.open_case(session, expediente_id=expediente.id, mode="replay", state=S.RCA_FAVOURABLE)

    rows = {r["id"]: r for r in client.get("/api/cases", params={"limit": cases.MAX_PAGE}).json()}

    assert rows[snapshot.id]["imported"] is True
    assert rows[three_cases["newer"].id]["imported"] is False


def test_a_replay_case_with_a_step_is_not_imported(client: TestClient, session: Session) -> None:
    project = Project(key="seia:9104", name="Proyecto 9104")
    session.add(project)
    session.flush()
    expediente = Expediente(project_id=project.id, seia_id=9104, name="DIA 9104")
    session.add(expediente)
    session.flush()
    replayed = cases.open_case(session, expediente_id=expediente.id, mode="replay", state=S.FILED)
    cases.apply_event(session, replayed.id, fsm.Event.ADMIT, fsm.Actor.SEA, idempotency_key="k1")

    rows = {r["id"]: r for r in client.get("/api/cases", params={"limit": cases.MAX_PAGE}).json()}

    assert rows[replayed.id]["imported"] is False


def test_history_rows_carry_their_legal_time_when_the_record_gives_one(
    client: TestClient, session: Session, three_cases: dict[str, SeiaCase]
) -> None:
    case = three_cases["older"]
    filed_on = datetime(2024, 2, 5, 10, tzinfo=UTC)
    cases.apply_event(session, case.id, fsm.Event.ADMIT, fsm.Actor.SEA, idempotency_key="k1", occurred_at=filed_on)

    [row] = client.get(f"/api/cases/{case.id}").json()["history"]

    assert row["occurred_at"].startswith("2024-02-05")
