"""HIF-155: the demo path end to end, through the API, as the three roles see it.

On a fresh simulation case (an EIA at ``admitted``, its PAC open today, opened the way
``make seed-demos`` opens one):

1. the vecino files an observation in the open window;
2. the evaluador (``sea``) issues the ICSARA (admitted -> awaiting_adenda);
3. the titular files the Adenda (-> adenda_review);
4. the evaluador records ``close_pac``.

After every step each role's ``GET /api/cases/{id}?actor=`` gives the same state, history and facts, and
``enabled[]`` exactly the generated kernel's rows for that role (``fsm.TABLE``, not a hand list).
A step the law does not allow yet (the ICE before participation closes) is refused with its legal source,
read from the same table.

A role here is the ``actor`` the request claims: every call is made as the dev user, so this tests the
kernel's gating by actor, not who may claim which role (that is the role gating of HIF-139, ADR-0029).
``close_pac`` is a recorded step that changes neither the state nor the window: nothing sets the
``participation_closed`` fact yet, so the ICE stays refused after it (asserted below, so the gap stays visible).
"""

from datetime import UTC, date, datetime, timedelta
from typing import Any

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from hif_db.models import Expediente, ParticipationProcess, Project
from platform_api.api.participation import utc_now
from platform_api.services import cases
from platform_api.services import seia_fsm_gen as fsm

# 15:00 UTC on 2026-12-06 is noon in Santiago: the same date on both sides.
NOW = datetime(2026, 12, 6, 15, 0, tzinfo=UTC)
TODAY = date(2026, 12, 6)
FACTS = ["is_eia"]  # the simulation's standing fact, the only one
ROLES = {"vecino": fsm.Actor.CITIZEN, "evaluador": fsm.Actor.SEA, "titular": fsm.Actor.TITULAR}


def open_simulation(session: Session) -> tuple[int, int]:
    """A demo simulation as the seed opens one: its own platform expediente beside the real one, the case at
    ``admitted`` with the instrument's fact, and a PAC window open from today. (The seed also writes an
    assumption row, which #132's base has no API for yet; #146's actor-matrix test covers that row.)"""
    project = Project(key="seia:9155", name="Línea Sintética")
    session.add(project)
    session.flush()
    session.add(Expediente(project_id=project.id, seia_id=9155, name="Línea Sintética EIA", instrument="EIA"))
    sim = Expediente(project_id=project.id, origin="platform", name="Línea Sintética (simulación)", instrument="EIA")
    session.add(sim)
    session.flush()
    window = ParticipationProcess(
        expediente_id=sim.id, kind="pac", round=None, opens_on=TODAY, closes_on=TODAY + timedelta(days=30)
    )
    session.add(window)
    case = cases.open_case(
        session,
        mode="simulation",
        state=fsm.State.ADMITTED,
        expediente_id=sim.id,
        facts=frozenset({"is_eia"}),
    )
    session.flush()
    return case.id, window.id


@pytest.fixture
def pinned(client: TestClient) -> TestClient:
    app = client.app
    assert isinstance(app, FastAPI)
    app.dependency_overrides[utc_now] = lambda: NOW
    return client


def _kernel_moves(state: str, actor: fsm.Actor, facts: list[str]) -> list[dict[str, Any]]:
    return sorted(
        (
            {
                "event": row.event.value,
                "to_state": row.target.value,
                "legal_source": row.legal_source,
                "missing_guards": [g for g in row.guards if g not in facts],
                "inferred": row.inferred,
            }
            for row in fsm.TABLE
            if row.source.value == state and row.actor is actor
        ),
        key=lambda move: (move["event"], move["to_state"]),
    )


def _views_agree(client: TestClient, case_id: int, state: str) -> list[dict[str, Any]]:
    """Every role sees ``state`` and one history; each its own kernel moves. The shared history."""
    views = {}
    for role, actor in ROLES.items():
        response = client.get(f"/api/cases/{case_id}", params={"actor": actor.value})
        assert response.status_code == 200, response.text
        views[role] = response.json()
    history = views["vecino"]["history"]
    for role, view in views.items():
        assert (view["state"], view["facts"]) == (state, FACTS), role
        assert view["history"] == history, role
        enabled = sorted(view["enabled"], key=lambda move: (move["event"], move["to_state"]))
        assert enabled == _kernel_moves(state, ROLES[role], FACTS), role
    return list(history)


def _step(client: TestClient, case_id: int, event: fsm.Event, actor: fsm.Actor, key: str) -> Any:
    return client.post(
        f"/api/cases/{case_id}/events", json={"event": event.value, "actor": actor.value, "idempotency_key": key}
    )


def _rule(source: fsm.State, event: fsm.Event, actor: fsm.Actor) -> fsm.Transition:
    [row] = [r for r in fsm.TABLE if (r.source, r.event, r.actor) == (source, event, actor)]
    return row


def _steps(history: list[dict[str, Any]]) -> list[tuple[str, str, str]]:
    return [(row["event"], row["actor"], row["to_state"]) for row in history if row["kind"] == "step"]


def _enabled_events(client: TestClient, case_id: int, actor: fsm.Actor) -> set[str]:
    view = client.get(f"/api/cases/{case_id}", params={"actor": actor.value}).json()
    return {move["event"] for move in view["enabled"]}


def test_the_demo_path_across_the_three_roles(pinned: TestClient, session: Session) -> None:
    case_id, window_id = open_simulation(session)
    start = _views_agree(pinned, case_id, "admitted")
    assert _steps(start) == []
    assert "issue_icsara" in _enabled_events(pinned, case_id, fsm.Actor.SEA)
    assert "file_adenda" not in _enabled_events(pinned, case_id, fsm.Actor.TITULAR)

    # 1. The vecino files an observation in the open PAC: no kernel step, the window counts it.
    filed = pinned.post(
        f"/api/cases/{case_id}/participation/{window_id}/observations",
        json={"text": "Me preocupa el agua del estero.", "idempotency_key": "demo-obs-1"},
    )
    assert filed.status_code == 201, filed.text
    assert _views_agree(pinned, case_id, "admitted") == start
    [pac] = pinned.get(f"/api/cases/{case_id}/participation").json()["windows"]
    assert (pac["id"], pac["status"], pac["observations"]) == (window_id, "open", 1)

    # A step the law does not allow yet: the ICE needs participation closed.
    ice = _rule(fsm.State.ADMITTED, fsm.Event.ISSUE_ICE, fsm.Actor.SEA)
    assert ice.guards == ("participation_closed",)
    refused = _step(pinned, case_id, fsm.Event.ISSUE_ICE, fsm.Actor.SEA, "demo-ice-early")
    assert refused.status_code == 409
    assert refused.json()["legal_source"] == ice.legal_source
    assert "participation_closed" in refused.json()["reason"]
    assert _views_agree(pinned, case_id, "admitted") == start  # nothing recorded

    # 2. The evaluador issues the ICSARA.
    assert _step(pinned, case_id, fsm.Event.ISSUE_ICSARA, fsm.Actor.SEA, "demo-icsara").status_code == 200
    history = _views_agree(pinned, case_id, "awaiting_adenda")
    assert _steps(history) == [("issue_icsara", "sea", "awaiting_adenda")]
    assert "file_adenda" in _enabled_events(pinned, case_id, fsm.Actor.TITULAR)

    # 3. The titular files the Adenda.
    assert _step(pinned, case_id, fsm.Event.FILE_ADENDA, fsm.Actor.TITULAR, "demo-adenda").status_code == 200
    history = _views_agree(pinned, case_id, "adenda_review")
    assert _steps(history) == [
        ("issue_icsara", "sea", "awaiting_adenda"),
        ("file_adenda", "titular", "adenda_review"),
    ]

    # 4. The evaluador records close_pac: the state stays, the step is recorded with its source.
    closed = _step(pinned, case_id, fsm.Event.CLOSE_PAC, fsm.Actor.SEA, "demo-close-pac")
    assert closed.status_code == 200, closed.text
    history = _views_agree(pinned, case_id, "adenda_review")
    assert _steps(history) == [
        ("issue_icsara", "sea", "awaiting_adenda"),
        ("file_adenda", "titular", "adenda_review"),
        ("close_pac", "sea", "adenda_review"),
    ]
    assert all(row["legal_source"] for row in history if row["kind"] == "step")
    assert [row["seq"] for row in history] == list(range(1, len(history) + 1))
    # Known gap: close_pac sets no participation_closed fact, so the ICE is still refused and the window open.
    assert _step(pinned, case_id, fsm.Event.ISSUE_ICE, fsm.Actor.SEA, "demo-ice-after").status_code == 409
    [pac] = pinned.get(f"/api/cases/{case_id}/participation").json()["windows"]
    assert pac["status"] == "open"


def test_a_retried_step_is_recorded_once(pinned: TestClient, session: Session) -> None:
    case_id, _ = open_simulation(session)
    first = _step(pinned, case_id, fsm.Event.ISSUE_ICSARA, fsm.Actor.SEA, "demo-icsara")
    again = _step(pinned, case_id, fsm.Event.ISSUE_ICSARA, fsm.Actor.SEA, "demo-icsara")
    assert (first.status_code, again.status_code) == (200, 200)
    assert again.json()["version"] == first.json()["version"]
    assert len(_steps(_views_agree(pinned, case_id, "awaiting_adenda"))) == 1


def test_the_wrong_role_cannot_take_another_roles_step(pinned: TestClient, session: Session) -> None:
    case_id, _ = open_simulation(session)
    refused = _step(pinned, case_id, fsm.Event.ISSUE_ICSARA, fsm.Actor.TITULAR, "titular-icsara")
    assert refused.status_code == 409
    # The rule that gives the step to the SEA.
    assert (
        refused.json()["legal_source"] == _rule(fsm.State.ADMITTED, fsm.Event.ISSUE_ICSARA, fsm.Actor.SEA).legal_source
    )
    _views_agree(pinned, case_id, "admitted")
