"""The actor of a case step comes from the caller's identity, not the request body (judge review J-08).

A signed-in user acts only as the kernel actors their Cognito group allows: evaluador as the SEA or
an agency, titular as the titular, vecino as a citizen. The dev caller (local work, ?rol= demos) may
act as anyone.
"""

import itertools
from typing import cast

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from hif_db.models import Project, SeiaCase
from platform_api.api.auth import get_authenticator
from platform_api.services import cases
from platform_api.services import seia_fsm_gen as fsm
from platform_api.services.auth import Caller


class _Signed:
    def __init__(self, *groups: str) -> None:
        self.groups = groups

    def authenticate(self, _token: str | None) -> Caller:
        return Caller(sub="u-1", username="u-1", email="u@example.org", groups=self.groups, scopes=(), mode="cognito")


@pytest.fixture
def case(session: Session) -> SeiaCase:
    project = Project(key="seia:actor-1", name="Synthetic")
    session.add(project)
    session.flush()
    return cases.open_case(
        session, project_id=project.id, mode="simulation", state=fsm.State.ADMITTED, facts={"is_eia"}
    )


def _as(client: TestClient, *groups: str) -> None:
    cast("FastAPI", client.app).dependency_overrides[get_authenticator] = lambda: _Signed(*groups)


def _post(client: TestClient, case: SeiaCase, event: str, actor: str) -> int:
    body = {"event": event, "actor": actor, "idempotency_key": f"{event}-{actor}"}
    return client.post(f"/api/cases/{case.id}/events", json=body, headers={"Authorization": "Bearer t"}).status_code


def test_a_vecino_cannot_act_as_the_sea(client: TestClient, case: SeiaCase) -> None:
    _as(client, "vecino")
    response = client.post(
        f"/api/cases/{case.id}/events",
        json={"event": "issue_ice", "actor": "sea", "idempotency_key": "k"},
        headers={"Authorization": "Bearer t"},
    )
    assert response.status_code == 403
    assert "no puedes actuar como" in response.json()["detail"]
    assert "te agregue al grupo «evaluador»" in response.json()["detail"]


def test_an_evaluador_acts_as_the_sea(client: TestClient, case: SeiaCase) -> None:
    _as(client, "Evaluador")
    assert _post(client, case, "issue_icsara", "sea") == 200


def test_a_titular_cannot_act_as_a_citizen(client: TestClient, case: SeiaCase) -> None:
    _as(client, "titular")
    assert _post(client, case, "request_invalidacion", "citizen") == 403


def test_a_user_in_no_role_group_acts_as_no_one(client: TestClient, case: SeiaCase) -> None:
    _as(client)
    assert _post(client, case, "issue_icsara", "sea") == 403


def test_the_dev_caller_may_act_as_anyone(client: TestClient, case: SeiaCase) -> None:
    assert _post(client, case, "issue_icsara", "sea") == 200


# Judge review J-25: the facts a step is judged on are the server's, never the client's.
_KEYS = (f"step-{n}" for n in itertools.count())


def _step(client: TestClient, case: SeiaCase, event: str, actor: str, **extra: object) -> int:
    body = {"event": event, "actor": actor, "idempotency_key": next(_KEYS), **extra}
    return client.post(f"/api/cases/{case.id}/events", json=body).status_code


def test_a_client_sent_fact_is_ignored(client: TestClient, case: SeiaCase) -> None:
    # The EIA's PAC is open: claiming participation closed does not let the SEA issue the ICE.
    assert _step(client, case, "issue_ice", "sea", facts=["participation_closed"]) == 409


def test_a_second_icsara_round_works_while_rounds_are_left(client: TestClient, case: SeiaCase) -> None:
    assert _step(client, case, "issue_icsara", "sea") == 200
    assert _step(client, case, "file_adenda", "titular") == 200
    assert _step(client, case, "issue_icsara", "sea") == 200  # the complementario (RSEIA arts. 41, 43, 53)
    assert _step(client, case, "file_adenda", "titular", facts=["x"]) == 200
    assert _step(client, case, "issue_icsara", "sea", facts=["icsara_rounds_left"]) == 409  # none left
