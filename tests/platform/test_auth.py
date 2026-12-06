"""Authentication (ADR-0026): Cognito access tokens on writes, the dev bypass, and fail-closed."""

from collections.abc import Iterator
from dataclasses import asdict
from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from hif_db.session import get_session
from platform_api.api.auth import get_authenticator
from platform_api.main import create_app
from platform_api.services.auth import AuthDisabled, Authenticator, DevAuthenticator, load_authenticator
from platform_api.settings import Settings
from tests.platform.cognito_fake import CONFIG, EMAIL, SUB, FakePool


@pytest.fixture
def pool() -> FakePool:
    return FakePool()


def _client(session: Session, authenticator: Authenticator) -> Iterator[TestClient]:
    app = create_app()
    app.dependency_overrides[get_session] = lambda: session
    app.dependency_overrides[get_authenticator] = lambda: authenticator
    with TestClient(app) as c:
        yield c


@pytest.fixture
def cognito_client(session: Session, pool: FakePool) -> Iterator[TestClient]:
    yield from _client(session, pool.verifier())


@pytest.fixture
def dev_client(session: Session) -> Iterator[TestClient]:
    yield from _client(session, DevAuthenticator(email="dev@localhost"))


@pytest.fixture
def disabled_client(session: Session) -> Iterator[TestClient]:
    yield from _client(session, AuthDisabled())


def _bearer(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def _write(client: TestClient, headers: dict[str, str]) -> int:
    return int(client.post("/api/items", json={"name": "x"}, headers=headers).status_code)


# ── Cognito ────────────────────────────────────────────────────────────────────


def test_a_valid_access_token_may_write(cognito_client: TestClient, pool: FakePool) -> None:
    assert _write(cognito_client, _bearer(pool.token())) == 201


def test_me_returns_the_caller_with_the_verified_email(cognito_client: TestClient, pool: FakePool) -> None:
    response = cognito_client.get("/api/me", headers=_bearer(pool.token()))
    assert response.status_code == 200
    assert response.json() == {
        "sub": SUB,
        "username": SUB,
        "email": EMAIL,
        "groups": ["operators"],
        "scopes": ["openid", "email", "profile"],
        "mode": "cognito",
    }
    assert pool.userinfo_fetches == [f"https://{CONFIG.domain}/oauth2/userInfo"]


def test_the_email_is_fetched_once_per_user(cognito_client: TestClient, pool: FakePool) -> None:
    for _ in range(3):
        assert cognito_client.get("/api/me", headers=_bearer(pool.token())).status_code == 200
    assert len(pool.userinfo_fetches) == 1
    assert len(pool.jwks_fetches) == 1


def test_an_unverified_email_is_refused(cognito_client: TestClient, pool: FakePool) -> None:
    pool.email_verified = "false"
    assert cognito_client.get("/api/me", headers=_bearer(pool.token())).status_code == 403


@pytest.mark.parametrize(
    ("label", "claims"),
    [
        ("expired", {"exp": int((datetime.now(UTC) - timedelta(minutes=5)).timestamp())}),
        ("id token", {"token_use": "id"}),
        ("other client", {"client_id": "someone-else"}),
        ("other pool", {"iss": "https://cognito-idp.us-east-1.amazonaws.com/us-east-1_Other"}),
        ("no exp", {"exp": None}),
        ("no sub", {"sub": None}),
    ],
)
def test_a_bad_token_is_401(cognito_client: TestClient, pool: FakePool, label: str, claims: dict[str, object]) -> None:
    response = cognito_client.post("/api/items", json={"name": "x"}, headers=_bearer(pool.token(**claims)))
    assert response.status_code == 401, label
    assert response.headers["WWW-Authenticate"].startswith("Bearer")


def test_a_forged_signature_is_401(cognito_client: TestClient, pool: FakePool) -> None:
    assert _write(cognito_client, _bearer(pool.forged())) == 401


def test_garbage_and_missing_tokens_are_401(cognito_client: TestClient) -> None:
    assert _write(cognito_client, _bearer("not-a-jwt")) == 401
    missing = cognito_client.post("/api/items", json={"name": "x"})
    assert missing.status_code == 401
    assert missing.headers["WWW-Authenticate"] == "Bearer"
    assert cognito_client.get("/api/me").status_code == 401


def test_a_rotated_key_is_picked_up(cognito_client: TestClient, pool: FakePool) -> None:
    assert _write(cognito_client, _bearer(pool.token())) == 201
    pool.rotate("key-2")
    pool.now += 60  # past the JWKS refetch throttle
    assert _write(cognito_client, _bearer(pool.token())) == 201
    assert len(pool.jwks_fetches) == 2


def test_unknown_keys_do_not_hammer_the_jwks(cognito_client: TestClient, pool: FakePool) -> None:
    assert _write(cognito_client, _bearer(pool.token())) == 201
    pool.kid = "never-published"  # the JWKS now answers with this kid but tokens below are forged
    for _ in range(5):
        assert _write(cognito_client, _bearer(pool.forged())) == 401
    assert len(pool.jwks_fetches) <= 2


def test_reads_need_no_token(cognito_client: TestClient) -> None:
    assert cognito_client.get("/api/items").status_code == 200
    assert cognito_client.get("/api/projects", params={"lat": -33.45, "lon": -70.66}).status_code == 200


def test_auth_config_tells_the_web_app_how_to_sign_in(cognito_client: TestClient) -> None:
    assert cognito_client.get("/api/auth/config").json() == {
        "mode": "cognito",
        "region": CONFIG.region,
        "user_pool_id": CONFIG.user_pool_id,
        "client_id": CONFIG.client_id,
        "domain": CONFIG.domain,
    }


# ── Dev bypass ─────────────────────────────────────────────────────────────────


def test_dev_mode_writes_without_a_token(dev_client: TestClient) -> None:
    assert _write(dev_client, {}) == 201


def test_dev_mode_me_is_the_dev_user(dev_client: TestClient) -> None:
    body = dev_client.get("/api/me").json()
    assert body["email"] == "dev@localhost"
    assert body["mode"] == "dev"
    assert dev_client.get("/api/auth/config").json() == {"mode": "dev", "email": "dev@localhost"}


# ── Not configured: fail closed ────────────────────────────────────────────────


def test_disabled_refuses_writes_with_503(disabled_client: TestClient) -> None:
    response = disabled_client.post("/api/items", json={"name": "x"})
    assert response.status_code == 503
    assert response.json()["detail"] == "authentication is not configured"
    assert disabled_client.get("/api/me").status_code == 503
    assert disabled_client.get("/api/items").status_code == 200
    assert disabled_client.get("/api/auth/config").json() == {"mode": "disabled"}


# ── Loading from settings ──────────────────────────────────────────────────────


def test_the_default_is_disabled() -> None:
    assert isinstance(load_authenticator(Settings(auth_mode="disabled")), AuthDisabled)


def test_dev_mode_loads_the_dev_user() -> None:
    authenticator = load_authenticator(Settings(auth_mode="dev", dev_user_email="me@localhost"))
    assert isinstance(authenticator, DevAuthenticator)
    assert authenticator.email == "me@localhost"


def test_cognito_mode_without_its_settings_fails_at_startup(monkeypatch: pytest.MonkeyPatch) -> None:
    for name in ("REGION", "USER_POOL_ID", "CLIENT_ID", "DOMAIN"):
        monkeypatch.delenv(f"PLATFORM_COGNITO_{name}", raising=False)
    with pytest.raises(ValueError, match="PLATFORM_COGNITO_"):
        load_authenticator(Settings(auth_mode="cognito"))


def test_cognito_mode_reads_its_settings(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("PLATFORM_COGNITO_REGION", CONFIG.region)
    monkeypatch.setenv("PLATFORM_COGNITO_USER_POOL_ID", CONFIG.user_pool_id)
    monkeypatch.setenv("PLATFORM_COGNITO_CLIENT_ID", CONFIG.client_id)
    monkeypatch.setenv("PLATFORM_COGNITO_DOMAIN", CONFIG.domain)
    authenticator = load_authenticator(Settings(auth_mode="cognito"))
    assert asdict(authenticator.public_config()) == {
        "mode": "cognito",
        "region": CONFIG.region,
        "user_pool_id": CONFIG.user_pool_id,
        "client_id": CONFIG.client_id,
        "domain": CONFIG.domain,
    }
