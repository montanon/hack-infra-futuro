"""Runtime configuration, read from the environment (or a local ``.env`` that is never committed).

The database connection is configured in ``hif_db.settings`` (``DB_*``), shared by every app.
"""

from functools import lru_cache
from typing import Literal

from pydantic import Field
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
