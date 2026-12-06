"""HIF-117: the signed-in user's notifications API. Every route reads or changes only the caller's rows."""

from typing import cast

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session
from sqlmodel import col

from hif_db.models import AppUser, CaseFollower, Expediente, Notification, Project, SeiaCase
from platform_api.api.auth import get_authenticator
from platform_api.services import cases
from platform_api.services import seia_fsm_gen as fsm
from platform_api.services.auth import MissingTokenError

ROUTES = [
    ("put", "/api/me/profile"),
    ("patch", "/api/me/notification-settings"),
    ("get", "/api/notifications"),
    ("get", "/api/notifications/unread-count"),
    ("post", "/api/notifications/1/read"),
    ("post", "/api/notifications/read-all"),
    ("get", "/api/cases/1/follow"),
    ("put", "/api/cases/1/follow"),
    ("delete", "/api/cases/1/follow"),
]


@pytest.fixture
def case(session: Session) -> SeiaCase:
    project = Project(key="seia:7070", name="Línea de Transmisión Norte")
    session.add(project)
    session.flush()
    expediente = Expediente(project_id=project.id, seia_id=7070, name="Línea de Transmisión Norte")
    session.add(expediente)
    session.flush()
    return cases.open_case(session, expediente_id=expediente.id, mode="live", state=fsm.State.FILED)


def me(session: Session) -> AppUser:
    return session.scalars(select(AppUser).where(col(AppUser.cognito_sub) == "dev")).one()


def other_user(session: Session) -> AppUser:
    user = AppUser(cognito_sub="someone-else", email="else@example.org", display_name="Else")
    session.add(user)
    session.flush()
    return user


def notice(session: Session, user: AppUser, case: SeiaCase, n: int) -> Notification:
    row = Notification(
        user_id=user.id,
        case_id=case.id,
        kind="state_changed",
        title=f"Aviso {n}",
        body="…",
        action_url=f"/casos/{case.id}",
        dedup_key=f"test:{n}",
    )
    session.add(row)
    session.flush()
    return row


class _NoToken:
    def authenticate(self, _token: str | None) -> object:
        raise MissingTokenError("no token")


@pytest.mark.parametrize(("method", "path"), ROUTES)
def test_every_route_is_401_without_a_token(client: TestClient, method: str, path: str) -> None:
    cast("FastAPI", client.app).dependency_overrides[get_authenticator] = _NoToken
    response = client.request(method, path, json={"email_opt_out": True})

    assert response.status_code == 401


def test_profile_sync_creates_the_caller_from_their_verified_identity(client: TestClient, session: Session) -> None:
    response = client.put("/api/me/profile")

    assert response.status_code == 200
    assert response.json()["email"] == "dev@localhost"
    assert response.json()["display_name"] is None  # the Cognito username is not a name
    assert response.json()["email_opt_out"] is False
    assert me(session).email == "dev@localhost"


def test_the_inbox_lists_only_my_notices_newest_first_and_pages(
    client: TestClient, session: Session, case: SeiaCase
) -> None:
    client.put("/api/me/profile")
    mine = [notice(session, me(session), case, n) for n in range(3)]
    notice(session, other_user(session), case, 99)

    page = client.get("/api/notifications", params={"limit": 2}).json()
    assert [n["id"] for n in page] == [mine[2].id, mine[1].id]
    rest = client.get("/api/notifications", params={"before": page[-1]["id"]}).json()
    assert [n["id"] for n in rest] == [mine[0].id]


def test_reading_counts_and_unread_filter(client: TestClient, session: Session, case: SeiaCase) -> None:
    client.put("/api/me/profile")
    first, second = notice(session, me(session), case, 1), notice(session, me(session), case, 2)
    assert client.get("/api/notifications/unread-count").json() == {"unread": 2}

    assert client.post(f"/api/notifications/{first.id}/read").status_code == 204
    assert client.post(f"/api/notifications/{first.id}/read").status_code == 204  # idempotent
    assert client.get("/api/notifications/unread-count").json() == {"unread": 1}
    assert [n["id"] for n in client.get("/api/notifications", params={"unread": True}).json()] == [second.id]

    assert client.post("/api/notifications/read-all").json() == {"marked": 1}
    assert client.get("/api/notifications/unread-count").json() == {"unread": 0}


def test_another_users_notice_is_404_and_stays_unread(client: TestClient, session: Session, case: SeiaCase) -> None:
    theirs = notice(session, other_user(session), case, 1)

    assert client.post(f"/api/notifications/{theirs.id}/read").status_code == 404
    client.post("/api/notifications/read-all")
    session.refresh(theirs)
    assert theirs.read_at is None


def test_following_is_idempotent_and_unfollowing_removes_it(
    client: TestClient, session: Session, case: SeiaCase
) -> None:
    assert client.get(f"/api/cases/{case.id}/follow").json() == {"following": False}
    assert client.put(f"/api/cases/{case.id}/follow").status_code == 204
    assert client.put(f"/api/cases/{case.id}/follow").status_code == 204
    assert client.get(f"/api/cases/{case.id}/follow").json() == {"following": True}

    def follows() -> int:
        stmt = select(CaseFollower).where(
            col(CaseFollower.case_id) == case.id, col(CaseFollower.user_id) == me(session).id
        )
        return len(list(session.scalars(stmt)))

    assert follows() == 1
    assert client.delete(f"/api/cases/{case.id}/follow").status_code == 204
    assert follows() == 0


def test_following_a_case_that_does_not_exist_is_404(client: TestClient) -> None:
    assert client.put("/api/cases/987654/follow").status_code == 404


def test_opting_out_of_email_is_kept_across_profile_syncs(client: TestClient, session: Session) -> None:
    assert client.patch("/api/me/notification-settings", json={"email_opt_out": True}).json()["email_opt_out"] is True
    client.put("/api/me/profile")

    assert me(session).email_opt_out is True


def test_a_notice_that_does_not_exist_is_404(client: TestClient) -> None:
    assert client.post("/api/notifications/987654/read").status_code == 404


def test_a_deactivated_account_is_403_everywhere(client: TestClient, session: Session) -> None:
    client.put("/api/me/profile")
    me(session).active = False
    session.flush()

    assert client.get("/api/notifications").status_code == 403
    assert client.put("/api/me/profile").status_code == 403
    assert me(session).active is False  # a sync never reactivates
