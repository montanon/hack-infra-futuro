"""Task 2 of the UI redesign: start a simulation from any step of a benchmark's real history.

``POST /api/simulations {replay_case_id, upto_seq}`` opens a new simulation case behind an assumption row
(seq 1) and takes the replay's steps up to ``upto_seq`` through the kernel, each with its recorded actor,
guards and legal time: replay seq N is the fork's seq N + 1. The replay case is only read. A step the kernel
refuses leaves nothing behind. A step requested on a replay case is refused: the real record is read-only.

Synthetic replays only (no real names), built through the case service as the seed builds them.
"""

from dataclasses import dataclass
from datetime import UTC, date, datetime
from typing import cast

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session
from sqlmodel import col

from hif_db.models import CaseEvent, Expediente, ParticipationProcess, Project, SeiaCase
from platform_api.api.auth import get_authenticator
from platform_api.api.routers.participation import utc_now
from platform_api.services import cases
from platform_api.services import seia_fsm_gen as fsm
from platform_api.services.auth import Caller

E, A, S = fsm.Event, fsm.Actor, fsm.State
NOW = datetime(2026, 12, 6, 15, 0, tzinfo=UTC)  # noon in Santiago
TODAY = date(2026, 12, 6)


@dataclass(frozen=True)
class Planned:
    event: fsm.Event
    actor: fsm.Actor
    on: date
    facts: frozenset[str] = frozenset()


# An EIA through ICSARA, Adenda, a new participation round, the PAC's close, the ICE and the RCA.
EIA = [
    Planned(E.FILE_EIA, A.TITULAR, date(2024, 2, 1)),
    Planned(E.ADMIT, A.SEA, date(2024, 2, 5)),
    Planned(E.PUBLISH_EXTRACT, A.TITULAR, date(2024, 2, 10)),
    Planned(E.ISSUE_ICSARA, A.SEA, date(2024, 5, 10)),
    Planned(E.FILE_ADENDA, A.TITULAR, date(2024, 8, 10)),
    Planned(
        E.OPEN_NEW_PARTICIPATION_ROUND,
        A.SEA,
        date(2024, 8, 20),
        frozenset({"adenda_substantive", "new_round_due"}),
    ),
    Planned(E.CLOSE_NEW_PARTICIPATION_ROUND, A.SEA, date(2024, 9, 20)),
    Planned(E.CLOSE_PAC, A.SEA, date(2024, 9, 21)),
    Planned(E.ISSUE_ICE, A.SEA, date(2024, 10, 1)),
    Planned(E.QUALIFY_FAVOURABLY, A.SEA, date(2024, 11, 1)),
]

# A DIA whose PAC a citizen requests and the SEA orders, and whose period the clock ends.
DIA = [
    Planned(E.FILE_DIA, A.TITULAR, date(2024, 2, 1), frozenset({"no_art_11_effect"})),
    Planned(E.ADMIT, A.SEA, date(2024, 2, 5)),
    Planned(E.REQUEST_PAC, A.CITIZEN, date(2024, 2, 12)),
    Planned(E.OPEN_PAC, A.SEA, date(2024, 2, 20), frozenset({"pac_due"})),
    Planned(E.PAC_PERIOD_ENDS, A.CLOCK, date(2024, 3, 25), frozenset({"pac_period_lapsed"})),
    Planned(E.ISSUE_ICSARA, A.SEA, date(2024, 4, 1)),
]


def _replay(session: Session, plan: list[Planned], *, instrument: str) -> SeiaCase:
    """A replay case on a synthetic real expediente, stepped as the seed steps one."""
    project = Project(key=f"seia:sim-{instrument}", name="Proyecto Sintético")
    session.add(project)
    session.flush()
    real = Expediente(
        project_id=project.id, seia_id=9_100_000_000 + len(plan), name="Proyecto Sintético", instrument=instrument
    )
    session.add(real)
    session.flush()
    case = cases.open_case(session, mode="replay", state=S.TO_BE_FILED, expediente_id=real.id)
    for n, planned in enumerate(plan, start=1):
        case = cases.apply_event(
            session,
            case.id,
            planned.event,
            planned.actor,
            idempotency_key=f"seed:{n}",
            facts=planned.facts,
            system=planned.actor in cases.SYSTEM_ACTORS,
            occurred_at=datetime(planned.on.year, planned.on.month, planned.on.day, 15, tzinfo=UTC),
        )
    return case


@pytest.fixture
def pinned(client: TestClient) -> TestClient:
    app = client.app
    assert isinstance(app, FastAPI)
    app.dependency_overrides[utc_now] = lambda: NOW
    return client


def _snapshot(session: Session, case_id: int) -> list[tuple[int, str | None, str | None]]:
    return [(e.seq, e.event, e.to_state) for e in cases.history(session, case_id)]


def _counts(session: Session) -> list[int]:
    models = (SeiaCase, CaseEvent, Expediente, ParticipationProcess)
    return [session.scalar(select(func.count()).select_from(m)) or 0 for m in models]


@pytest.mark.parametrize(("plan", "instrument"), [(EIA, "EIA"), (DIA, "DIA")], ids=["eia", "dia"])
def test_a_fork_at_every_step_reaches_the_replays_state_and_leaves_it_unchanged(
    pinned: TestClient, session: Session, plan: list[Planned], instrument: str
) -> None:
    replay = _replay(session, plan, instrument=instrument)
    real = session.get_one(Expediente, replay.expediente_id)
    before = _snapshot(session, replay.id)
    rows = cases.history(session, replay.id)

    for row in rows:
        response = pinned.post(
            "/api/simulations", json={"replay_case_id": replay.id, "upto_seq": row.seq, "idempotency_key": "k"}
        )

        assert response.status_code == 201, response.text
        body = response.json()
        assert (body["state"], body["replay_case_id"], body["upto_seq"]) == (row.to_state, replay.id, row.seq)
        fork = cases.get_case(session, body["id"])
        assert (fork.mode, fork.state, fork.version) == ("simulation", row.to_state, row.seq + 1)
        history = cases.history(session, fork.id)
        assumption, *steps = history
        assert (assumption.seq, assumption.kind) == (1, "assumption")
        assert f"paso {row.seq}" in (assumption.legal_source or "")
        assert f"#{replay.id}" in (assumption.legal_source or "")
        replayed = [r for r in rows if r.seq <= row.seq]
        assert [(s.seq, s.event, s.actor, s.to_state, s.occurred_at) for s in steps] == [
            (r.seq + 1, r.event, r.actor, r.to_state, r.occurred_at) for r in replayed
        ]
        own = session.get_one(Expediente, fork.expediente_id)
        assert (own.origin, own.project_id, own.instrument, own.seia_id) == (
            "platform",
            real.project_id,
            instrument,
            None,
        )

    assert _snapshot(session, replay.id) == before
    assert cases.get_case(session, replay.id).version == len(rows)


def _windows(session: Session, case_id: int) -> list[tuple[str, int | None, date | None, date | None]]:
    case = cases.get_case(session, case_id)
    return [
        (w.kind, w.round, w.opens_on, w.closes_on)
        for w in session.scalars(
            select(ParticipationProcess).where(col(ParticipationProcess.expediente_id) == case.expediente_id)
        )
    ]


def test_a_fork_with_its_pac_open_gets_a_window_open_from_today(pinned: TestClient, session: Session) -> None:
    replay = _replay(session, EIA, instrument="EIA")

    admitted = pinned.post(
        "/api/simulations", json={"replay_case_id": replay.id, "upto_seq": 2, "idempotency_key": "k"}
    ).json()
    closed = pinned.post(
        "/api/simulations", json={"replay_case_id": replay.id, "upto_seq": 8, "idempotency_key": "k"}
    ).json()
    new_round = pinned.post(
        "/api/simulations", json={"replay_case_id": replay.id, "upto_seq": 6, "idempotency_key": "k"}
    ).json()

    assert _windows(session, admitted["id"]) == [("pac", None, TODAY, date(2027, 1, 5))]
    # Past its PAC the fork opens nothing: the windows its retaken steps recorded (HIF-217) all closed
    # on the real expediente's dates, before today.
    assert all(closes is not None and closes < TODAY for _, _, _, closes in _windows(session, closed["id"]))
    assert ("pac_new_round", 1, TODAY, date(2027, 1, 5)) in _windows(session, new_round["id"])
    listed = pinned.get(f"/api/cases/{admitted['id']}/participation")
    assert listed.status_code == 200, listed.text
    assert [w["status"] for w in listed.json()["windows"]] == ["open"]


def test_a_step_the_kernel_refuses_returns_409_and_keeps_nothing(pinned: TestClient, session: Session) -> None:
    # The record's PAC close was judged on a fact (`pac_due`) its row does not keep: the fork cannot re-take it.
    plan = [
        Planned(E.FILE_DIA, A.TITULAR, date(2024, 2, 1), frozenset({"no_art_11_effect"})),
        Planned(E.ADMIT, A.SEA, date(2024, 2, 5)),
        Planned(E.CLOSE_PAC, A.SEA, date(2024, 3, 5), frozenset({"pac_due"})),
    ]
    replay = _replay(session, plan, instrument="DIA")
    counts = _counts(session)

    response = pinned.post(
        "/api/simulations", json={"replay_case_id": replay.id, "upto_seq": 3, "idempotency_key": "k"}
    )

    assert response.status_code == 409, response.text
    body = response.json()
    assert body["step"] == 3
    assert body["reason"].startswith("No se pudo reproducir el paso 3")
    assert body["legal_source"]
    assert _counts(session) == counts


@pytest.mark.parametrize("upto_seq", [0, 7])
def test_a_step_outside_the_replays_history_is_unprocessable(
    pinned: TestClient, session: Session, upto_seq: int
) -> None:
    replay = _replay(session, DIA, instrument="DIA")

    response = pinned.post(
        "/api/simulations", json={"replay_case_id": replay.id, "upto_seq": upto_seq, "idempotency_key": "k"}
    )

    assert response.status_code == 422, response.text


def test_an_unknown_or_non_replay_case_is_not_found(pinned: TestClient, session: Session) -> None:
    replay = _replay(session, DIA, instrument="DIA")
    fork = pinned.post(
        "/api/simulations", json={"replay_case_id": replay.id, "upto_seq": 2, "idempotency_key": "k"}
    ).json()

    unknown = pinned.post(
        "/api/simulations", json={"replay_case_id": 999_999_999, "upto_seq": 1, "idempotency_key": "k"}
    )
    simulation = pinned.post(
        "/api/simulations", json={"replay_case_id": fork["id"], "upto_seq": 1, "idempotency_key": "k"}
    )

    assert (unknown.status_code, simulation.status_code) == (404, 404)


def test_a_step_on_a_replay_case_is_refused_as_read_only(pinned: TestClient, session: Session) -> None:
    replay = _replay(session, EIA[:2], instrument="EIA")

    response = pinned.post(
        f"/api/cases/{replay.id}/events", json={"event": "issue_icsara", "actor": "sea", "idempotency_key": "k"}
    )

    assert response.status_code == 409
    assert response.json()["reason"] == "El expediente real es de solo lectura"
    assert cases.get_case(session, replay.id).version == 2


class _Signed:
    def __init__(self, *groups: str) -> None:
        self.groups = groups

    def authenticate(self, _token: str | None) -> Caller:
        return Caller(sub="u-1", username="u-1", email="u@example.org", groups=self.groups, scopes=(), mode="cognito")


@pytest.mark.parametrize("groups", [(), ("vecino",), ("titular",)])
def test_only_an_evaluador_may_start_a_simulation(
    pinned: TestClient, session: Session, groups: tuple[str, ...]
) -> None:
    replay = _replay(session, EIA, instrument="EIA")
    before = _counts(session)
    cast("FastAPI", pinned.app).dependency_overrides[get_authenticator] = lambda: _Signed(*groups)

    response = pinned.post(
        "/api/simulations",
        json={"replay_case_id": replay.id, "upto_seq": 2, "idempotency_key": "k"},
        headers={"Authorization": "Bearer t"},
    )

    assert response.status_code == 403, response.text
    assert "evaluador" in response.json()["detail"]
    assert _counts(session) == before


def test_an_evaluador_may_start_a_simulation(pinned: TestClient, session: Session) -> None:
    replay = _replay(session, EIA, instrument="EIA")
    cast("FastAPI", pinned.app).dependency_overrides[get_authenticator] = lambda: _Signed("Evaluador")

    response = pinned.post(
        "/api/simulations",
        json={"replay_case_id": replay.id, "upto_seq": 2, "idempotency_key": "k"},
        headers={"Authorization": "Bearer t"},
    )

    assert response.status_code == 201, response.text


def test_a_fork_is_listed_as_forked_so_it_never_becomes_the_current_simulation(
    pinned: TestClient, session: Session
) -> None:
    replay = _replay(session, EIA, instrument="EIA")
    expediente = session.get(Expediente, replay.expediente_id)
    assert expediente is not None
    seeded = cases.open_case(session, project_id=expediente.project_id, mode="simulation", state=fsm.State.ADMITTED)
    fork = pinned.post(
        "/api/simulations", json={"replay_case_id": replay.id, "upto_seq": 2, "idempotency_key": "k"}
    ).json()

    listed = pinned.get("/api/cases", params={"project_id": expediente.project_id, "mode": "simulation"}).json()

    assert {c["id"]: c["forked"] for c in listed} == {seeded.id: False, fork["id"]: True}


def test_a_real_expedientes_case_offers_no_step(pinned: TestClient, session: Session) -> None:
    replay = _replay(session, EIA, instrument="EIA")

    for actor in ("sea", "titular", "citizen"):
        body = pinned.get(f"/api/cases/{replay.id}", params={"actor": actor}).json()
        assert body["enabled"] == [], actor


def test_a_retried_fork_with_the_same_key_returns_the_first_simulation(pinned: TestClient, session: Session) -> None:
    """A double click on "reproducir desde aquí" sends the same key twice: one simulation, not two."""
    replay = _replay(session, DIA, instrument="DIA")
    request = {"replay_case_id": replay.id, "upto_seq": 2, "idempotency_key": "click-1"}

    first = pinned.post("/api/simulations", json=request)
    counts = _counts(session)
    again = pinned.post("/api/simulations", json=request)
    other = pinned.post("/api/simulations", json={**request, "idempotency_key": "click-2"})

    assert (first.status_code, again.status_code, other.status_code) == (201, 201, 201)
    assert again.json() == first.json()
    assert other.json()["id"] != first.json()["id"]
    assert _counts(session)[0] == counts[0] + 1  # only the second key opened a case


def test_a_fork_needs_an_idempotency_key(pinned: TestClient, session: Session) -> None:
    replay = _replay(session, DIA, instrument="DIA")

    response = pinned.post("/api/simulations", json={"replay_case_id": replay.id, "upto_seq": 2})

    assert response.status_code == 422
