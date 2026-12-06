"""Runtime configuration, read from the environment (or a local ``.env`` that is never committed).

The database connection is configured in ``hif_db.settings`` (``DB_*``), shared by every app.
"""

import os
from functools import lru_cache
from typing import Literal, Self

from pydantic import Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

AuthMode = Literal["disabled", "dev", "cognito"]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_prefix="PLATFORM_", extra="ignore")

    cors_origins: list[str] = ["http://localhost:5173"]

    # ADR-0026. ``cognito`` verifies Cognito access tokens (production, set by Terraform);
    # ``dev`` lets every request through as ``dev_user_email`` (local work only);
    # ``disabled``, the default, refuses every write, so a deploy that forgot its config fails closed.
    auth_mode: AuthMode = "disabled"
    dev_user_email: str = Field(default="dev@localhost", min_length=3)

    @model_validator(mode="after")
    def _no_dev_auth_on_ecs(self) -> Self:
        # ECS sets ECS_CONTAINER_METADATA_URI* in every task. Dev mode there would let anyone write.
        if self.auth_mode == "dev" and any(name.startswith("ECS_CONTAINER_METADATA_URI") for name in os.environ):
            raise ValueError("PLATFORM_AUTH_MODE=dev is refused on ECS: it lets anyone write (ADR-0026)")
        return self


class CognitoSettings(BaseSettings):
    """The user pool the API trusts (ADR-0026). Every field is required: read only in ``cognito`` mode."""

    model_config = SettingsConfigDict(env_file=".env", env_prefix="PLATFORM_COGNITO_", extra="ignore")

    region: str = Field(min_length=1)
    user_pool_id: str = Field(min_length=1)
    client_id: str = Field(min_length=1)
    # The managed login host, without scheme: <prefix>.auth.<region>.amazoncognito.com
    domain: str = Field(min_length=1)


@lru_cache
def get_settings() -> Settings:
    return Settings()
