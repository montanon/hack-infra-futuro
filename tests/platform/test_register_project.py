"""HIF-40: the titular registers a project in the app; it becomes a live case at the kernel's start.

``POST /api/projects`` creates the project, its platform expediente (origin ``platform``, the chosen
instrument) and a live case at IDEA. From there every move is a kernel step: no state is set by hand.
"""

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session
from sqlmodel import col

from hif_db.models import AppUser, Expediente, Organization, OrganizationMember, Project, SeiaCase
from hif_db.repositories.registration import Registered, Registrations
from platform_api.api.auth import get_authenticator
from platform_api.services import registration
from platform_api.services.auth import Caller


@dataclass(frozen=True)
class RoleAuthenticator:
    """A signed-in (Cognito) user in one role group, without a token."""

    group: str
    sub: str = ""

    def authenticate(self, token: str | None) -> Caller:
        del token
        return Caller(
            sub=self.sub or f"user-{self.group}",
            username=self.group,
            email="",
            groups=(self.group,),
            scopes=(),
            mode="cognito",
        )


@pytest.fixture
def as_role(client: TestClient) -> Callable[..., TestClient]:
    app = client.app
    assert isinstance(app, FastAPI)

    def _as(group: str, sub: str = "") -> TestClient:
        app.dependency_overrides[get_authenticator] = lambda: RoleAuthenticator(group, sub)
        return client

    return _as


def _register(client: TestClient, **overrides: Any) -> Any:
    body = {"name": "Parque Solar Sintético", "instrument": "EIA", "idempotency_key": "registro-1"} | overrides
    return client.post("/api/projects", json=body)


def _step(client: TestClient, case_id: int, event: str, actor: str) -> Any:
    return client.post(
        f"/api/cases/{case_id}/events", json={"event": event, "actor": actor, "idempotency_key": f"{case_id}-{event}"}
    )


def test_the_titular_registers_a_project_as_a_live_case_at_the_start(
    as_role: Callable[..., TestClient], session: Session
) -> None:
    response = _register(as_role("titular"))

    assert response.status_code == 201, response.text
    body = response.json()
    assert body["state"] == "idea"
    assert body["name"] == "Parque Solar Sintético"
    case = session.get(SeiaCase, body["case_id"])
    assert case is not None
    assert (case.mode, case.state, case.facts) == ("live", "idea", [])
    expediente = session.get(Expediente, case.expediente_id)
    assert expediente is not None
    assert (expediente.origin, expediente.instrument, expediente.seia_id) == ("platform", "EIA", None)
    assert expediente.titular_id is None  # the caller belongs to no organisation: none is invented
    project = session.get(Project, expediente.project_id)
    assert project is not None
    assert project.name == "Parque Solar Sintético"


def test_a_retry_with_the_same_key_returns_the_same_project(client: TestClient, session: Session) -> None:
    first = _register(client).json()
    again = _register(client)

    assert again.status_code == 201
    assert again.json() == first
    assert len(session.scalars(select(Project).where(col(Project.name) == "Parque Solar Sintético")).all()) == 1


def test_another_key_registers_another_project(client: TestClient) -> None:
    first = _register(client).json()
    second = _register(client, idempotency_key="registro-2").json()

    assert second["case_id"] != first["case_id"]


def test_a_vecino_or_the_evaluador_cannot_register(as_role: Callable[..., TestClient]) -> None:
    assert _register(as_role("vecino")).status_code == 403
    assert _register(as_role("evaluador")).status_code == 403


@pytest.mark.parametrize(
    "overrides",
    [{"name": "  "}, {"name": ""}, {"instrument": "XYZ"}, {"instrument": None}, {"idempotency_key": ""}],
)
def test_a_malformed_registration_is_refused(client: TestClient, overrides: dict[str, Any]) -> None:
    assert _register(client, **overrides).status_code == 422


def test_a_registered_eia_goes_through_the_kernel_to_admission(client: TestClient) -> None:
    case_id = _register(client).json()["case_id"]

    assert _step(client, case_id, "assess_listed", "titular").json()["state"] == "to_be_filed"
    filed = _step(client, case_id, "file_eia", "titular").json()
    assert filed["state"] == "filed"
    assert "is_eia" in filed["facts"]  # from the filing step, not from the registration
    assert _step(client, case_id, "admit", "sea").json()["state"] == "admitted"


def test_the_callers_organisation_becomes_the_titular(as_role: Callable[..., TestClient], session: Session) -> None:
    user = AppUser(cognito_sub="user-titular")
    company = Organization(slug="empresa-sintetica", name="Empresa Sintética", kind="company")
    session.add_all([user, company])
    session.flush()
    session.add(OrganizationMember(user_id=user.id, organization_id=company.id))
    session.flush()

    case = session.get(SeiaCase, _register(as_role("titular")).json()["case_id"])

    assert case is not None
    expediente = session.get(Expediente, case.expediente_id)
    assert expediente is not None
    assert expediente.titular_id == company.id


def test_the_same_key_from_another_titular_registers_their_own_project(as_role: Callable[..., TestClient]) -> None:
    """An idempotency key is the caller's: another titular reusing it never gets the first one's case."""
    mine = _register(as_role("titular", "titular-a")).json()
    theirs = _register(as_role("titular", "titular-b"), name="Otro Proyecto").json()

    assert theirs["case_id"] != mine["case_id"]
    assert theirs["name"] == "Otro Proyecto"


def test_the_clients_key_is_never_stored_as_given(client: TestClient, session: Session) -> None:
    """The project key is public map data: the client's key goes in only hashed."""
    case = session.get(SeiaCase, _register(client, idempotency_key="correo@ejemplo.cl").json()["case_id"])
    assert case is not None
    expediente = session.get(Expediente, case.expediente_id)
    assert expediente is not None
    project = session.get(Project, expediente.project_id)
    assert project is not None
    assert "correo" not in project.key
    assert project.key.startswith("plataforma:")


def test_the_longest_key_accepted_still_registers(client: TestClient) -> None:
    assert _register(client, idempotency_key="k" * 200).status_code == 201
    assert _register(client, idempotency_key="k" * 201).status_code == 422


class LateRegistrations(Registrations):
    """Its first look misses, as the loser's does when it comes before the winner commits."""

    looked = False

    def find(self, key: str) -> Registered | None:
        if not self.looked:
            self.looked = True
            return None
        return super().find(key)


def test_a_registration_that_loses_a_race_returns_the_winner(session: Session) -> None:
    """Two requests with one key: the second insert hits the unique key and reads the first's registration."""
    first = registration.register(session, name="Ganador", instrument="EIA", idempotency_key="r", caller_sub="s")
    repo = LateRegistrations(session)

    again = registration.register_with(repo, name="Perdedor", instrument="EIA", idempotency_key="r", caller_sub="s")

    assert again.case.id == first.case.id
    assert again.project.name == "Ganador"


def test_a_member_of_several_organisations_is_not_assigned_one(
    as_role: Callable[..., TestClient], session: Session
) -> None:
    user = AppUser(cognito_sub="user-titular")
    companies = [Organization(slug=f"empresa-{n}", name=f"Empresa {n}", kind="company") for n in (1, 2)]
    session.add_all([user, *companies])
    session.flush()
    session.add_all([OrganizationMember(user_id=user.id, organization_id=c.id) for c in companies])
    session.flush()

    case = session.get(SeiaCase, _register(as_role("titular")).json()["case_id"])
    assert case is not None
    expediente = session.get(Expediente, case.expediente_id)
    assert expediente is not None
    assert expediente.titular_id is None
