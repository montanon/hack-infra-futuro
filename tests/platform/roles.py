"""A signed-in Cognito caller in one role group, for API tests."""

from dataclasses import dataclass

from platform_api.services.auth import Caller


@dataclass(frozen=True)
class RoleAuthenticator:
    """A signed-in (Cognito) user in one role group, without a token."""

    group: str

    def authenticate(self, token: str | None) -> Caller:
        del token
        return Caller(
            sub=f"user-{self.group}", username=self.group, email="", groups=(self.group,), scopes=(), mode="cognito"
        )
