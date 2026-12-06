"""HIF-155: the demo path end to end, through the API, as the three roles see it.

On a fresh simulation case (an EIA at ``admitted``, its PAC open today, opened the way
``make seed-demos`` opens one):

1. the vecino files an observation in the open window;
2. the evaluador (``sea``) issues the ICSARA (admitted -> awaiting_adenda);
3. the titular files the Adenda (-> adenda_review);
4. the evaluador records ``close_pac``, which closes participation;
5. the evaluador issues the ICE (adenda_review -> ice_issued).

After every step each role's ``GET /api/cases/{id}?actor=`` gives the same state, history and facts, and
``enabled[]`` exactly the generated kernel's rows for that role (``fsm.TABLE``, not a hand list).
A step the law does not allow yet (the ICE before participation closes) is refused with its legal source,
read from the same table.

A role here is the ``actor`` the request claims: every call is made as the dev user, so this tests the
kernel's gating by actor, not who may claim which role (that is the role gating of HIF-139, ADR-0029).
``participation_closed`` is derived from the history at each step, never stored (HIF-168, #169): after
``close_pac`` each role's ``enabled[]`` is judged on it too. The window's own status after the close is
#170's (tests/platform/test_participation.py).
"""

from datetime import UTC, date, datetime
from typing import Any

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session
from sqlmodel import col

from hif_db.models import Expediente, ParticipationProcess, Project
from platform_api.api.routers.participation import utc_now
from platform_api.services import case_facts, cases
from platform_api.services import seia_fsm_gen as fsm
from scripts.seia_replay import seed
from scripts.seia_replay.seed import KIMAL, SIMULATION_REASON, SIMULATIONS

# 15:00 UTC on 2026-12-06 is noon in Santiago: the same date on both sides.
NOW = datetime(2026, 12, 6, 15, 0, tzinfo=UTC)
TODAY = date(2026, 12, 6)
DEMO = SIMULATIONS[KIMAL]  # the seed's EIA simulation: admitted, its PAC open
FACTS = sorted(DEMO.facts)  # the simulation's standing facts
ROLES = {"vecino": fsm.Actor.CITIZEN, "evaluador": fsm.Actor.SEA, "titular": fsm.Actor.TITULAR}


def open_simulation(session: Session) -> tuple[int, int]:
    """A demo simulation opened by the seed's own code (``seed._simulation``) beside a synthetic real
    expediente: its platform expediente, the case at the seed's state and facts with its assumption row, and
    the PAC window the seed opens from today. The case id and the window id."""
    project = Project(key="seia:9155", name="Línea Sintética")
    session.add(project)
    session.flush()
    real = Expediente(project_id=project.id, seia_id=9155, name="Línea Sintética EIA", instrument="EIA")
    session.add(real)
    session.flush()
    case_id = seed._simulation(session, real, DEMO, TODAY)  # the seed's own opening, on purpose
    case = cases.get_case(session, case_id)
    [window] = session.scalars(
        select(ParticipationProcess).where(col(ParticipationProcess.expediente_id) == case.expediente_id)
    )
    session.flush()
    return case_id, window.id


@pytest.fixture
def pinned(client: TestClient) -> TestClient:
    app = client.app
    assert isinstance(app, FastAPI)
    app.dependency_overrides[utc_now] = lambda: NOW
    return client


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
                [g for g in row.guards if g not in facts],
                frozenset(facts),
                frozenset(_declarable(row.event, actor, list(row.guards), steps)),
            )
        ),
        key=lambda move: (move["event"], move["to_state"]),
    )


def _views_agree(client: TestClient, session: Session, case_id: int, state: str) -> list[dict[str, Any]]:
    """Every role sees ``state`` and one history; each its own kernel moves, judged on the facts the kernel
    judges on now: the standing ones plus those derived from the history (``cases.guard_facts``: pac_open,
    participation_closed), which the view lists too. The shared history."""
    judged = sorted(cases.guard_facts(cases.history(session, case_id), FACTS, on=cases.legal_day(None)))
    views = {}
    for role, actor in ROLES.items():
        response = client.get(f"/api/cases/{case_id}", params={"actor": actor.value})
        assert response.status_code == 200, response.text
        views[role] = response.json()
    history = views["vecino"]["history"]
    for role, view in views.items():
        assert (view["state"], view["facts"]) == (state, judged), role
        assert view["history"] == history, role
        enabled = sorted(view["enabled"], key=lambda move: (move["event"], move["to_state"]))
        assert enabled == _kernel_moves(state, ROLES[role], judged, [e["event"] for e in history]), role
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


def _missing(client: TestClient, case_id: int, actor: fsm.Actor, event: fsm.Event) -> list[str] | None:
    """What ``actor``'s move ``event`` still lacks, from the API's ``enabled[]``; None when it is not listed."""
    view = client.get(f"/api/cases/{case_id}", params={"actor": actor.value}).json()
    moves = [m for m in view["enabled"] if m["event"] == event.value]
    return None if not moves else list(moves[0]["missing_guards"])


def test_the_demo_path_across_the_three_roles(pinned: TestClient, session: Session) -> None:
    case_id, window_id = open_simulation(session)
    start = _views_agree(pinned, session, case_id, "admitted")
    assert _steps(start) == []
    first = start[0]  # the seed's assumption row: why the case starts at admitted
    assert (first["kind"], first["seq"], first["legal_source"]) == ("assumption", 1, SIMULATION_REASON)
    assert _missing(pinned, case_id, fsm.Actor.SEA, fsm.Event.ISSUE_ICSARA) == []
    assert _missing(pinned, case_id, fsm.Actor.SEA, fsm.Event.ISSUE_ICE) == ["participation_closed"]
    assert _missing(pinned, case_id, fsm.Actor.TITULAR, fsm.Event.FILE_ADENDA) is None

    # 1. The vecino files an observation in the open PAC: no kernel step, the window counts it.
    filed = pinned.post(
        f"/api/cases/{case_id}/participation/{window_id}/observations",
        json={"text": "Me preocupa el agua del estero.", "idempotency_key": "demo-obs-1"},
    )
    assert filed.status_code == 201, filed.text
    assert _views_agree(pinned, session, case_id, "admitted") == start
    [pac] = pinned.get(f"/api/cases/{case_id}/participation").json()["windows"]
    assert (pac["id"], pac["status"], pac["observations"]) == (window_id, "open", 1)

    # A step the law does not allow yet: the ICE needs participation closed.
    ice = _rule(fsm.State.ADMITTED, fsm.Event.ISSUE_ICE, fsm.Actor.SEA)
    assert ice.guards == ("participation_closed",)
    refused = _step(pinned, case_id, fsm.Event.ISSUE_ICE, fsm.Actor.SEA, "demo-ice-early")
    assert refused.status_code == 409
    assert refused.json()["legal_source"] == ice.legal_source
    assert "participation_closed" in refused.json()["reason"]
    assert _views_agree(pinned, session, case_id, "admitted") == start  # nothing recorded

    # 2. The evaluador issues the ICSARA.
    assert _step(pinned, case_id, fsm.Event.ISSUE_ICSARA, fsm.Actor.SEA, "demo-icsara").status_code == 200
    history = _views_agree(pinned, session, case_id, "awaiting_adenda")
    assert _steps(history) == [("issue_icsara", "sea", "awaiting_adenda")]
    assert _missing(pinned, case_id, fsm.Actor.TITULAR, fsm.Event.FILE_ADENDA) == []

    # 3. The titular files the Adenda.
    assert _step(pinned, case_id, fsm.Event.FILE_ADENDA, fsm.Actor.TITULAR, "demo-adenda").status_code == 200
    history = _views_agree(pinned, session, case_id, "adenda_review")
    assert _steps(history) == [
        ("issue_icsara", "sea", "awaiting_adenda"),
        ("file_adenda", "titular", "adenda_review"),
    ]

    # 4. The evaluador records close_pac: the state stays, participation is closed from now on.
    closed = _step(pinned, case_id, fsm.Event.CLOSE_PAC, fsm.Actor.SEA, "demo-close-pac")
    assert closed.status_code == 200, closed.text
    history = _views_agree(pinned, session, case_id, "adenda_review")
    assert _steps(history) == [
        ("issue_icsara", "sea", "awaiting_adenda"),
        ("file_adenda", "titular", "adenda_review"),
        ("close_pac", "sea", "adenda_review"),
    ]
    assert all(row["legal_source"] for row in history if row["kind"] == "step")
    assert [row["seq"] for row in history] == list(range(1, len(history) + 1))
    assert _missing(pinned, case_id, fsm.Actor.SEA, fsm.Event.ISSUE_ICE) == []

    # 5. The ICE the law refused before is now taken, with its legal source.
    ice_after = _rule(fsm.State.ADENDA_REVIEW, fsm.Event.ISSUE_ICE, fsm.Actor.SEA)
    issued = _step(pinned, case_id, fsm.Event.ISSUE_ICE, fsm.Actor.SEA, "demo-ice")
    assert issued.status_code == 200, issued.text
    history = _views_agree(pinned, session, case_id, "ice_issued")
    assert _steps(history)[-1] == ("issue_ice", "sea", "ice_issued")
    assert history[-1]["legal_source"] == ice_after.legal_source


def test_a_retried_step_is_recorded_once(pinned: TestClient, session: Session) -> None:
    case_id, _ = open_simulation(session)
    first = _step(pinned, case_id, fsm.Event.ISSUE_ICSARA, fsm.Actor.SEA, "demo-icsara")
    again = _step(pinned, case_id, fsm.Event.ISSUE_ICSARA, fsm.Actor.SEA, "demo-icsara")
    assert (first.status_code, again.status_code) == (200, 200)
    assert again.json()["version"] == first.json()["version"]
    assert len(_steps(_views_agree(pinned, session, case_id, "awaiting_adenda"))) == 1


def test_the_wrong_role_cannot_take_another_roles_step(pinned: TestClient, session: Session) -> None:
    case_id, _ = open_simulation(session)
    refused = _step(pinned, case_id, fsm.Event.ISSUE_ICSARA, fsm.Actor.TITULAR, "titular-icsara")
    assert refused.status_code == 409
    # The rule that gives the step to the SEA.
    assert (
        refused.json()["legal_source"] == _rule(fsm.State.ADMITTED, fsm.Event.ISSUE_ICSARA, fsm.Actor.SEA).legal_source
    )
    _views_agree(pinned, session, case_id, "admitted")
