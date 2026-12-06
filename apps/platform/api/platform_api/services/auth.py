"""Who is calling (ADR-0029): Cognito access tokens in production, a fixed user in dev, nobody when off.

Three authenticators share one interface, chosen once at start-up from ``PLATFORM_AUTH_MODE``:

- ``TokenVerifier`` checks a Cognito access token: RS256 signature against the pool's JWKS, then
  ``iss``, ``exp``, ``token_use`` and ``client_id``. Access tokens carry no e-mail, so the verified
  e-mail comes from the pool's ``userInfo`` endpoint, cached per user.
- ``DevAuthenticator`` answers every request with one configured user, for local work.
- ``AuthDisabled`` refuses everyone, so a deploy without its configuration fails closed.
"""

import json
import logging
import threading
import time
import urllib.error
import urllib.request
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from typing import Literal, Protocol

import jwt
from pydantic import ValidationError

from platform_api.settings import CognitoSettings, Settings

logger = logging.getLogger(__name__)

JWKS_MIN_REFETCH_S = 30.0  # an unknown kid refetches the JWKS at most this often (key rotation, not a DoS lever)
EMAIL_CACHE_MAX = 10_000
EMAIL_TTL_S = 300.0  # how long a user's verified e-mail is trusted before asking userInfo again
CLOCK_SKEW_S = 30  # leeway on exp/iat between Cognito's clock and ours
HTTP_TIMEOUT_S = 5.0
ACCESS_USE = "access"  # the token_use of an access token; an ID token says "id"

JwksFetcher = Callable[[str], Mapping[str, object]]
UserInfoFetcher = Callable[[str, str], Mapping[str, object]]
Clock = Callable[[], float]


class AuthError(Exception):
    """Base of every authentication failure."""


class MissingTokenError(AuthError):
    """No bearer token on a request that needs one."""


class InvalidTokenError(AuthError):
    """The token is malformed, forged, expired or meant for someone else."""


class UnverifiedEmailError(AuthError):
    """The token is valid, but its user has no verified e-mail."""


class AuthNotConfiguredError(AuthError):
    """``PLATFORM_AUTH_MODE`` is ``disabled``: nobody can be authenticated."""


class AuthUnavailableError(AuthError):
    """Cognito could not be reached to check the token."""


@dataclass(frozen=True)
class Caller:
    sub: str
    username: str
    email: str
    groups: tuple[str, ...]
    scopes: tuple[str, ...]
    mode: Literal["dev", "cognito"]


@dataclass(frozen=True)
class CognitoConfig:
    region: str
    user_pool_id: str
    client_id: str
    domain: str

    @property
    def issuer(self) -> str:
        return f"https://cognito-idp.{self.region}.amazonaws.com/{self.user_pool_id}"

    @property
    def jwks_url(self) -> str:
        return f"{self.issuer}/.well-known/jwks.json"

    @property
    def userinfo_url(self) -> str:
        return f"https://{self.domain}/oauth2/userInfo"


@dataclass(frozen=True)
class CognitoPublicConfig:
    region: str
    user_pool_id: str
    client_id: str
    domain: str
    mode: Literal["cognito"] = "cognito"


@dataclass(frozen=True)
class DevPublicConfig:
    email: str
    mode: Literal["dev"] = "dev"


@dataclass(frozen=True)
class DisabledPublicConfig:
    mode: Literal["disabled"] = "disabled"


PublicConfig = CognitoPublicConfig | DevPublicConfig | DisabledPublicConfig


class Authenticator(Protocol):
    def authenticate(self, token: str | None) -> Caller:
        """The caller behind ``token`` (``None``: the request had no bearer token), or an ``AuthError``."""
        ...

    def public_config(self) -> PublicConfig:
        """What the web app needs to sign people in. Nothing in it is secret."""
        ...


class AuthDisabled:
    def authenticate(self, token: str | None) -> Caller:
        del token  # nobody is authenticated, whatever they send
        raise AuthNotConfiguredError("authentication is not configured")

    def public_config(self) -> DisabledPublicConfig:
        return DisabledPublicConfig()


@dataclass(frozen=True)
class DevAuthenticator:
    email: str

    def authenticate(self, token: str | None) -> Caller:
        del token  # dev mode trusts every request (ADR-0029)
        return Caller(sub="dev", username="dev", email=self.email, groups=("dev",), scopes=(), mode="dev")

    def public_config(self) -> DevPublicConfig:
        return DevPublicConfig(email=self.email)


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    """Cognito never redirects these calls; following one could carry the bearer token elsewhere."""

    def redirect_request(self, *args: object, **kwargs: object) -> None:
        del args, kwargs
        # None makes urllib raise the 3xx as an HTTPError instead of following it.


_OPENER = urllib.request.build_opener(_NoRedirect)


def _https_get_json(url: str, headers: Mapping[str, str]) -> Mapping[str, object]:
    if not url.startswith("https://"):
        raise ValueError(f"refusing a non-HTTPS URL: {url}")
    request = urllib.request.Request(url, headers=dict(headers))  # noqa: S310 - scheme checked to be https above
    with _OPENER.open(request, timeout=HTTP_TIMEOUT_S) as response:
        body = json.load(response)
    if not isinstance(body, dict):
        raise ValueError(f"{url} did not answer a JSON object")
    return body


def fetch_jwks_over_https(url: str) -> Mapping[str, object]:
    return _https_get_json(url, {})


def fetch_userinfo_over_https(url: str, access_token: str) -> Mapping[str, object]:
    return _https_get_json(url, {"Authorization": f"Bearer {access_token}"})


class TokenVerifier:
    """Verifies Cognito access tokens for one user pool and app client. Thread-safe."""

    def __init__(
        self,
        config: CognitoConfig,
        *,
        fetch_jwks: JwksFetcher = fetch_jwks_over_https,
        fetch_userinfo: UserInfoFetcher = fetch_userinfo_over_https,
        clock: Clock = time.monotonic,
    ) -> None:
        self._config = config
        self._fetch_jwks = fetch_jwks
        self._fetch_userinfo = fetch_userinfo
        self._clock = clock
        self._lock = threading.Lock()
        self._keys: dict[str, jwt.PyJWK] = {}
        self._last_jwks_fetch = float("-inf")
        self._emails: dict[str, tuple[str, float]] = {}

    def public_config(self) -> CognitoPublicConfig:
        c = self._config
        return CognitoPublicConfig(region=c.region, user_pool_id=c.user_pool_id, client_id=c.client_id, domain=c.domain)

    def authenticate(self, token: str | None) -> Caller:
        if token is None:
            raise MissingTokenError("a bearer token is required")
        claims = self._verified_claims(token)
        sub = str(claims["sub"])
        return Caller(
            sub=sub,
            username=str(claims.get("username", sub)),
            email=self._email(sub, token),
            groups=_strings(claims.get("cognito:groups", [])),
            scopes=tuple(str(claims.get("scope", "")).split()),
            mode="cognito",
        )

    def _verified_claims(self, token: str) -> Mapping[str, object]:
        try:
            header = jwt.get_unverified_header(token)
        except jwt.PyJWTError as exc:
            raise InvalidTokenError("the token is not a JWT") from exc
        kid = header.get("kid")
        if header.get("alg") != "RS256" or not isinstance(kid, str):
            raise InvalidTokenError("the token is not signed with a key of this pool")
        try:
            claims: dict[str, object] = jwt.decode(
                token,
                key=self._key(kid),
                algorithms=["RS256"],
                issuer=self._config.issuer,
                leeway=CLOCK_SKEW_S,
                # Cognito access tokens have no aud; client_id is checked below instead.
                options={"require": ["exp", "iat", "iss", "sub", "token_use", "client_id"], "verify_aud": False},
            )
        except jwt.PyJWTError as exc:
            raise InvalidTokenError(f"the token was refused: {exc}") from exc
        if claims["token_use"] != ACCESS_USE:
            raise InvalidTokenError("an access token is required, not an ID token")
        if claims["client_id"] != self._config.client_id:
            raise InvalidTokenError("the token was issued to another app client")
        return claims

    def _key(self, kid: str) -> jwt.PyJWK:
        with self._lock:
            key = self._keys.get(kid)
            due = key is None and self._clock() - self._last_jwks_fetch >= JWKS_MIN_REFETCH_S
            if due:
                self._last_jwks_fetch = self._clock()
            loaded = bool(self._keys)
        if key is not None:
            return key
        if not due:
            if not loaded:  # the first fetch is still in flight: not the caller's fault
                raise AuthUnavailableError("the identity provider could not be reached")
            raise InvalidTokenError("the token is not signed with a key of this pool")
        # Fetched outside the lock, so verifications with known keys never wait on the network.
        try:
            keys = self._load_keys()
        except AuthUnavailableError:
            with self._lock:
                self._last_jwks_fetch = float("-inf")  # a failed fetch must not throttle the retry
            raise
        with self._lock:
            self._keys = keys
        key = keys.get(kid)
        if key is None:
            raise InvalidTokenError("the token is not signed with a key of this pool")
        return key

    def _load_keys(self) -> dict[str, jwt.PyJWK]:
        try:
            jwks = self._fetch_jwks(self._config.jwks_url)
            key_set = jwt.PyJWKSet.from_dict(dict(jwks))
        except (OSError, ValueError, jwt.PyJWTError) as exc:
            logger.warning("could not load the Cognito JWKS: %s", exc)
            raise AuthUnavailableError("the identity provider could not be reached") from exc
        return {k.key_id: k for k in key_set.keys if k.key_id is not None}

    def _email(self, sub: str, token: str) -> str:
        now = self._clock()
        with self._lock:
            cached = self._emails.get(sub)
        if cached is not None and cached[1] > now:
            return cached[0]
        try:
            info = self._fetch_userinfo(self._config.userinfo_url, token)
        except urllib.error.HTTPError as exc:
            if exc.code in {400, 401, 403}:  # revoked at sign-out, or a token without the openid scope
                raise InvalidTokenError(f"Cognito refused the token ({exc.code})") from exc
            logger.warning("Cognito userInfo answered %s", exc.code)
            raise AuthUnavailableError("the identity provider could not be reached") from exc
        except (OSError, ValueError) as exc:
            logger.warning("could not reach Cognito userInfo: %s", exc)
            raise AuthUnavailableError("the identity provider could not be reached") from exc
        if info.get("sub") != sub:
            raise InvalidTokenError("userInfo answered for another user")
        email = info.get("email")
        # Cognito answers email_verified as the string "true"; accept a JSON boolean too.
        if not isinstance(email, str) or str(info.get("email_verified")).lower() != "true":
            raise UnverifiedEmailError("the account has no verified e-mail")
        with self._lock:
            if len(self._emails) >= EMAIL_CACHE_MAX:
                self._emails.clear()  # crude, but bounded; the next calls refill it
            self._emails[sub] = (email, now + EMAIL_TTL_S)
        return email


def _strings(value: object) -> tuple[str, ...]:
    return tuple(str(v) for v in value) if isinstance(value, Sequence) and not isinstance(value, str) else ()


def load_authenticator(settings: Settings) -> Authenticator:
    """The authenticator for ``settings.auth_mode``. A ``cognito`` mode with missing settings raises."""
    match settings.auth_mode:
        case "cognito":
            try:
                cognito = CognitoSettings()  # type: ignore[call-arg]  # pydantic-settings fills the fields from the environment
            except ValidationError as exc:
                missing = ", ".join(f"PLATFORM_COGNITO_{str(e['loc'][0]).upper()}" for e in exc.errors())
                raise ValueError(f"PLATFORM_AUTH_MODE=cognito needs {missing}") from exc
            return TokenVerifier(
                CognitoConfig(
                    region=cognito.region,
                    user_pool_id=cognito.user_pool_id,
                    client_id=cognito.client_id,
                    domain=cognito.domain,
                )
            )
        case "dev":
            logger.warning("PLATFORM_AUTH_MODE=dev: every request is %s, with no sign-in", settings.dev_user_email)
            return DevAuthenticator(email=settings.dev_user_email)
        case "disabled":
            return AuthDisabled()


# The kernel actors each Cognito role group may act as (judge review J-08). The group names are the
# web's roles (apps/platform/web/src/app/roles.ts), matched case-insensitively.
ROLE_ACTORS: dict[str, frozenset[str]] = {
    "evaluador": frozenset({"sea", "oaeca"}),
    "titular": frozenset({"titular"}),
    "vecino": frozenset({"citizen"}),
}


def groups_for(actor: str) -> list[str]:
    """The role groups whose members may act as ``actor``, to tell a refused user what to ask for."""
    return sorted(g for g, actors in ROLE_ACTORS.items() if actor in actors)


def may_act_as(caller: Caller, actor: str) -> bool:
    """Whether ``caller`` may fire a kernel step as ``actor``: the dev caller as anyone (local work and
    the ?rol= demo); a signed-in user only as their role groups allow, never as the body claims."""
    if caller.mode == "dev":
        return True
    groups = {g.strip().lower() for g in caller.groups}
    return any(actor in ROLE_ACTORS.get(g, frozenset()) for g in groups)
