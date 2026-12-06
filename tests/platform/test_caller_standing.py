"""HIF-214, ADR-0037: standing comes from the caller's own record, never from the client.

- Each step records the Cognito subject of the login that took it (ADR-0037, decided 2026-12-06).
- Each observation keeps a keyed hash of its filer's subject, never the subject itself, so the server can
  tell whether this caller filed one and the table alone says nobody's name.
- A citizen who filed an observation in the case's PAC may bring the reclamación for observations not
  considered (Ley 19.300 arts. 20, 29 inc. 4, 30 bis inc. 5; corpus `seia/appeals-and-rca.md`).
- Whoever brought a reclamación or asked for an invalidación is the one who may sue on it (Ley 20.600 arts.
  17, 18): the record says who.
"""

import hashlib
import hmac
from collections.abc import Callable
from dataclasses import dataclass
from datetime import timedelta
from typing import Any

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session
from sqlmodel import col

from hif_db.models import CaseEvent, CitizenObservation, Expediente, ParticipationProcess, Project, SeiaCase
from platform_api.api.auth import get_authenticator
from platform_api.services import cases, participation, standing
from platform_api.services import seia_fsm_gen as fsm
from platform_api.services.auth import Caller

KEY = "clave-de-prueba-solo-para-tests-0123456789"


@dataclass(frozen=True)
class RoleAuthenticator:
    group: str
    sub: str

    def authenticate(self, token: str | None) -> Caller:
        del token
        return Caller(sub=self.sub, username=self.sub, email="", groups=(self.group,), scopes=(), mode="cognito")


@pytest.fixture
def as_user(client: TestClient) -> Callable[[str, str], TestClient]:
    app = client.app
    assert isinstance(app, FastAPI)

    def _as(group: str, sub: str) -> TestClient:
        app.dependency_overrides[get_authenticator] = lambda: RoleAuthenticator(group, sub)
        return client

    return _as


@pytest.fixture
def observer_key(monkeypatch: pytest.MonkeyPatch) -> str:
    monkeypatch.setenv("PLATFORM_OBSERVER_KEY", KEY)
    return KEY


@pytest.fixture
def decided(session: Session) -> tuple[SeiaCase, int]:
    """An EIA with its RCA, inside the reclamación period, and a PAC window open today to file in."""
    project = Project(key="seia:214", name="Planta Sintética")
    session.add(project)
    session.flush()
    expediente = Expediente(project_id=project.id, seia_id=214, name="Planta Sintética EIA", instrument="EIA")
    session.add(expediente)
    session.flush()
    today = participation.today_in_chile()
    pac = ParticipationProcess(
        expediente_id=expediente.id,
        kind="pac",
        round=1,
        opens_on=today - timedelta(days=1),
        closes_on=today + timedelta(days=5),
    )
    session.add(pac)
    session.flush()
    case = cases.open_case(
        session,
        expediente_id=expediente.id,
        mode="simulation",
        state=fsm.State.RCA_FAVOURABLE,
        facts={"is_eia", "within_reclamacion_period"},
    )
    return case, pac.id


def _observe(client: TestClient, case_id: int, process_id: int, key: str) -> Any:
    body = {"text": "Me preocupa el agua del estero.", "idempotency_key": key}
    return client.post(f"/api/cases/{case_id}/participation/{process_id}/observations", json=body)


def _step(client: TestClient, case_id: int, event: str, actor: str, key: str) -> Any:
    return client.post(f"/api/cases/{case_id}/events", json={"event": event, "actor": actor, "idempotency_key": key})


def test_a_step_records_who_took_it(
    as_user: Callable[[str, str], TestClient], session: Session, decided: tuple[SeiaCase, int]
) -> None:
    case, _ = decided
    taken = _step(as_user("titular", "titular-sub-1"), case.id, "file_reclamacion", "titular", "rec-1")
    assert taken.status_code == 200, taken.text
    step = session.scalars(
        select(CaseEvent).where(col(CaseEvent.case_id) == case.id, col(CaseEvent.kind) == "step")
    ).one()
    assert step.taken_by == "titular-sub-1"


def test_an_observation_keeps_a_keyed_hash_of_its_filer_never_the_subject(
    as_user: Callable[[str, str], TestClient], session: Session, decided: tuple[SeiaCase, int], observer_key: str
) -> None:
    case, pac = decided
    assert _observe(as_user("vecino", "vecina-sub-1"), case.id, pac, "obs-1").status_code == 201

    stored = session.scalars(select(CitizenObservation)).one()
    expected = hmac.new(observer_key.encode(), b"vecina-sub-1", hashlib.sha256).hexdigest()
    assert stored.filer_key == expected
    assert "vecina-sub-1" not in str(stored.model_dump())


def test_a_citizen_who_filed_in_the_pac_may_bring_the_reclamacion(
    as_user: Callable[[str, str], TestClient], decided: tuple[SeiaCase, int], observer_key: str
) -> None:
    case, pac = decided
    vecina = as_user("vecino", "vecina-sub-1")
    assert _observe(vecina, case.id, pac, "obs-1").status_code == 201

    filed = _step(vecina, case.id, "file_reclamacion", "citizen", "rec-1")

    assert filed.status_code == 200, filed.text
    assert "actor_has_standing" in filed.json()["history"][-1]["guards"]


def test_a_citizen_who_filed_nothing_has_no_standing(
    as_user: Callable[[str, str], TestClient], decided: tuple[SeiaCase, int], observer_key: str
) -> None:
    case, pac = decided
    assert _observe(as_user("vecino", "vecina-sub-1"), case.id, pac, "obs-1").status_code == 201

    refused = _step(as_user("vecino", "otro-vecino"), case.id, "file_reclamacion", "citizen", "rec-2")

    assert refused.status_code == 409
    assert "actor_has_standing" in refused.text


def test_without_the_key_observations_are_filed_and_give_no_standing(
    as_user: Callable[[str, str], TestClient],
    session: Session,
    decided: tuple[SeiaCase, int],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv("PLATFORM_OBSERVER_KEY", raising=False)
    case, pac = decided
    vecina = as_user("vecino", "vecina-sub-1")
    assert _observe(vecina, case.id, pac, "obs-1").status_code == 201
    assert session.scalars(select(CitizenObservation)).one().filer_key is None

    assert _step(vecina, case.id, "file_reclamacion", "citizen", "rec-1").status_code == 409


def test_a_client_cannot_claim_standing(
    as_user: Callable[[str, str], TestClient], decided: tuple[SeiaCase, int]
) -> None:
    case, _ = decided
    body = {
        "event": "file_reclamacion",
        "actor": "citizen",
        "idempotency_key": "rec-claim",
        "facts": ["actor_has_standing"],
        "declarations": [],
    }
    vecino = as_user("vecino", "vecino-sub-2")
    assert vecino.post(f"/api/cases/{case.id}/events", json=body).status_code == 409
    body["declarations"] = ["actor_has_standing"]
    body["idempotency_key"] = "rec-claim-2"
    assert vecino.post(f"/api/cases/{case.id}/events", json=body).status_code == 422


def _steps(*taken: tuple[str, str]) -> list[CaseEvent]:
    return [
        CaseEvent(
            seq=n,
            kind="step",
            event=e,
            from_state="rca_favourable",
            kernel_sha256="k",
            idempotency_key=f"k{n}",
            taken_by=sub,
        )
        for n, (e, sub) in enumerate(taken, start=1)
    ]


def test_who_brought_a_recurso_is_read_from_the_steps() -> None:
    history = _steps(("file_reclamacion", "a"), ("request_invalidacion", "b"))

    assert standing.own_steps(history, "a") == frozenset({"actor_filed_reclamacion"})
    assert standing.own_steps(history, "b") == frozenset({"actor_requested_invalidacion"})
    assert standing.own_steps(history, "c") == frozenset()


def test_only_the_reclamacion_takes_standing_from_an_observation() -> None:
    """Reposición and invalidación need an interesado (Ley 19.880 art. 21): not decided (ADR-0037)."""
    assert frozenset({fsm.Event.FILE_RECLAMACION}) == standing.FROM_OBSERVATION
