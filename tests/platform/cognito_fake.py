"""A stand-in for a Cognito user pool: an RSA key, its JWKS, tokens signed with it, and the userInfo
answer (ADR-0026). Tests never reach AWS: the verifier is given this fake's fetchers.
"""

from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta

import jwt
from cryptography.hazmat.primitives.asymmetric import rsa
from jwt.algorithms import RSAAlgorithm

from platform_api.services.auth import CognitoConfig, TokenVerifier

CONFIG = CognitoConfig(
    region="us-east-1",
    user_pool_id="us-east-1_TestPool1",
    client_id="test-client-id",
    domain="hif-test.auth.us-east-1.amazoncognito.com",
)
SUB = "0b7e5c1a-1111-2222-3333-444455556666"
EMAIL = "operadora@example.com"


def _new_key() -> rsa.RSAPrivateKey:
    return rsa.generate_private_key(public_exponent=65537, key_size=2048)


@dataclass
class FakePool:
    kid: str = "key-1"
    key: rsa.RSAPrivateKey = field(default_factory=_new_key)
    email: str = EMAIL
    userinfo_sub: str = SUB  # whom userInfo answers for, whatever token it is given
    email_verified: str = "true"  # Cognito's userInfo answers booleans as strings
    jwks_fetches: list[str] = field(default_factory=list)
    userinfo_fetches: list[str] = field(default_factory=list)
    # Errors the next fetches raise, in order, instead of answering (a network blip, a refused token).
    jwks_failures: list[Exception] = field(default_factory=list)
    userinfo_failures: list[Exception] = field(default_factory=list)

    now: float = 0.0  # the verifier's clock; tests advance it

    def verifier(self) -> TokenVerifier:
        return TokenVerifier(
            CONFIG, fetch_jwks=self.fetch_jwks, fetch_userinfo=self.fetch_userinfo, clock=lambda: self.now
        )

    def jwks(self) -> dict[str, list[dict[str, str]]]:
        public = RSAAlgorithm.to_jwk(self.key.public_key(), as_dict=True)
        return {"keys": [{**public, "kid": self.kid, "alg": "RS256", "use": "sig"}]}

    def fetch_jwks(self, url: str) -> Mapping[str, object]:
        self.jwks_fetches.append(url)
        if self.jwks_failures:
            raise self.jwks_failures.pop(0)
        return self.jwks()

    def fetch_userinfo(self, url: str, access_token: str) -> Mapping[str, object]:
        del access_token  # the fake answers for userinfo_sub, as if the token were its
        self.userinfo_fetches.append(url)
        if self.userinfo_failures:
            raise self.userinfo_failures.pop(0)
        return {"sub": self.userinfo_sub, "email": self.email, "email_verified": self.email_verified}

    def rotate(self, kid: str) -> None:
        self.kid = kid
        self.key = _new_key()

    def token(self, **overrides: object) -> str:
        """An access token for ``CONFIG``; ``overrides`` replace or add claims (``None`` drops one)."""
        return self._sign(self.key, overrides)

    def forged(self, **overrides: object) -> str:
        """The same token, with this pool's ``kid`` but signed by a key the pool never published."""
        return self._sign(_new_key(), overrides)

    def _sign(self, signer: rsa.RSAPrivateKey, overrides: Mapping[str, object]) -> str:
        now = datetime.now(UTC)
        claims: dict[str, object] = {
            "sub": SUB,
            "iss": CONFIG.issuer,
            "client_id": CONFIG.client_id,
            "token_use": "access",
            "scope": "openid email profile",
            "username": SUB,
            "cognito:groups": ["operators"],
            "iat": int(now.timestamp()),
            "exp": int((now + timedelta(hours=1)).timestamp()),
        }
        claims.update(overrides)
        claims = {k: v for k, v in claims.items() if v is not None}
        return jwt.encode(claims, signer, algorithm="RS256", headers={"kid": self.kid})
