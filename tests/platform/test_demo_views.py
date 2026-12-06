"""HIF-155: every demo, seen by every kernel actor, through the API.

For each seeded demo case (replay and simulation) and each actor, ``GET /api/cases/{id}?actor=`` must give
the same state and history, ``enabled[]`` exactly the generated kernel's rows for that actor from that state
(derived here from ``fsm.TABLE``, not a hand list, so the test stays true as the kernel grows), and never an
assumption row shown as a step. Synthetic records, real demo tables (``tests/seia_replay/test_demos.py``).
"""

from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from hif_db.models import Expediente
from platform_api.services import case_facts, cases
from platform_api.services import seia_fsm_gen as fsm
from scripts.seia_replay.demos import DEMOS, current_simulation
from scripts.seia_replay.replay import CASES
from tests.seia_replay.test_demos import seed_all, store_demo_expedientes, write_demo_records


@pytest.fixture
def demo_cases(session: Session, tmp_path: Path) -> dict[str, int]:
    """Every demo case: ``<slug>:replay`` and ``<slug>:simulation`` -> case id."""
    stored = store_demo_expedientes(session)
    simulations = seed_all(session, write_demo_records(tmp_path))
    found = {}
    for slug, expediente in stored.items():
        replay = cases.find_case(session, expediente_id=expediente.id, mode="replay")
        assert replay is not None
        found[f"{slug}:replay"] = replay.id
        found[f"{slug}:simulation"] = simulations[slug]
    return found


def _declarable(event: fsm.Event, actor: fsm.Actor, missing: list[str], steps: list[str]) -> list[str]:
    """What the actor may state with the move (ADR-0037), read straight from the table."""
    allowed = case_facts.DECLARATIONS.get((event, actor))
    if allowed is None or (allowed.after is not None and allowed.after.value not in steps):
        return []
    return [g for g in missing if g in allowed.facts]


def _kernel_moves(state: str, actor: fsm.Actor, facts: list[str], steps: list[str]) -> list[dict[str, Any]]:
    return sorted(
        (
            {
                "event": row.event.value,
                "to_state": row.target.value,
                "legal_source": row.legal_source,
                "missing_guards": [g for g in row.guards if g not in facts],
                "inferred": row.inferred,
                "declarable": _declarable(row.event, actor, [g for g in row.guards if g not in facts], steps),
            }
            for row in fsm.TABLE
            if row.source.value == state
            and row.actor is actor
            # The view offers no move with nothing to act on, nor one whose outcome holds (HIF-168).
            and cases.is_offered(
                row.event,
                set(row.guards) - set(facts),
                frozenset(facts),
                frozenset(_declarable(row.event, actor, list(row.guards), steps)),
            )
        ),
        key=lambda move: (move["event"], move["to_state"]),
    )


def _view(client: TestClient, case_id: int, actor: fsm.Actor) -> dict[str, Any]:
    response = client.get(f"/api/cases/{case_id}", params={"actor": actor.value})
    assert response.status_code == 200, response.text
    body: dict[str, Any] = response.json()
    return body


def test_every_demo_case_seen_by_every_actor_agrees_with_the_kernel(
    client: TestClient, demo_cases: dict[str, int]
) -> None:
    assert len(demo_cases) == 2 * len(DEMOS)
    for name, case_id in demo_cases.items():
        views = {actor: _view(client, case_id, actor) for actor in fsm.Actor}
        reference = views[fsm.Actor.CITIZEN]
        for actor, view in views.items():
            where = f"{name} as {actor.value}"
            # One case, one truth: only enabled[] depends on who is looking.
            assert (view["state"], view["version"], view["facts"]) == (
                reference["state"],
                reference["version"],
                reference["facts"],
            ), where
            assert view["history"] == reference["history"], where
            enabled = sorted(view["enabled"], key=lambda move: (move["event"], move["to_state"]))
            # A real expediente (replay) is read-only: it offers no step to anyone.
            expected = (
                []
                if view["mode"] == "replay"
                else _kernel_moves(view["state"], actor, view["facts"], [e["event"] for e in view["history"]])
            )
            assert enabled == expected, where
            assert all(move["legal_source"] for move in enabled), where


def test_assumption_rows_are_never_shown_as_steps(client: TestClient, demo_cases: dict[str, int]) -> None:
    for name, case_id in demo_cases.items():
        view = _view(client, case_id, fsm.Actor.SEA)
        steps = [row for row in view["history"] if row["kind"] == "step"]
        assumptions = [row for row in view["history"] if row["kind"] == "assumption"]
        assert {row["kind"] for row in view["history"]} <= {"step", "assumption"}, name
        assert all(row["event"] and row["actor"] and row["legal_source"] for row in steps), name
        assert all(row["event"] is None and row["actor"] is None for row in assumptions), name
        assert all(row["from_state"] == row["to_state"] for row in assumptions), name
        expected_assumptions = 1 if name.endswith(":simulation") else 0
        assert len(assumptions) == expected_assumptions, name
        assert [row["seq"] for row in view["history"]] == list(range(1, view["version"] + 1)), name


def test_every_demo_is_listed_as_a_simulation_named_by_its_project(
    client: TestClient, demo_cases: dict[str, int]
) -> None:
    response = client.get("/api/cases", params={"mode": "simulation", "limit": cases.MAX_PAGE})
    assert response.status_code == 200
    rows = {row["id"]: row for row in response.json()}
    for slug, expediente in DEMOS.items():
        row = rows[demo_cases[f"{slug}:simulation"]]
        assert (row["mode"], row["state"], row["project"]["name"]) == ("simulation", "admitted", CASES[expediente].name)


def test_after_a_reset_the_highest_simulation_id_of_each_project_is_the_current_one(
    client: TestClient, session: Session, tmp_path: Path
) -> None:
    store_demo_expedientes(session)
    data = write_demo_records(tmp_path)
    old = seed_all(session, data)
    fresh = seed_all(session, data, reset=True)
    for slug in DEMOS:  # a stale tab steps every old simulation after the reset
        cases.apply_event(session, old[slug], fsm.Event.WITHDRAW, fsm.Actor.TITULAR, idempotency_key=f"stale-{slug}")

    rows = client.get("/api/cases", params={"mode": "simulation", "limit": cases.MAX_PAGE}).json()
    newest_per_project: dict[int, int] = {}
    for row in rows:
        project = row["project"]["id"]
        newest_per_project[project] = max(newest_per_project.get(project, 0), row["id"])
    for slug in DEMOS:
        sim = cases.get_case(session, fresh[slug])
        expediente = session.get(Expediente, sim.expediente_id)
        assert expediente is not None
        assert newest_per_project[expediente.project_id] == fresh[slug] == current_simulation(session, slug)
