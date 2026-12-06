"""Runtime configuration, read from the environment (or a local ``.env`` that is never committed).

The database connection is configured in ``hif_db.settings`` (``DB_*``), shared by every app.
"""

import os
from functools import lru_cache
from typing import Literal, Self

from pydantic import Field, SecretStr, ValidationError, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

AuthMode = Literal["disabled", "dev", "cognito"]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_prefix="PLATFORM_", extra="ignore")

    cors_origins: list[str] = ["http://localhost:5173"]

    # ADR-0029. ``cognito`` verifies Cognito access tokens (production, set by Terraform);
    # ``dev`` lets every request through as ``dev_user_email`` (local work only);
    # ``disabled``, the default, refuses every write, so a deploy that forgot its config fails closed.
    auth_mode: AuthMode = "disabled"
    dev_user_email: str = Field(default="dev@localhost", min_length=3)

    @model_validator(mode="after")
    def _no_dev_auth_on_ecs(self) -> Self:
        # ECS sets ECS_CONTAINER_METADATA_URI* in every task. Dev mode there would let anyone write.
        if self.auth_mode == "dev" and any(name.startswith("ECS_CONTAINER_METADATA_URI") for name in os.environ):
            raise ValueError("PLATFORM_AUTH_MODE=dev is refused on ECS: it lets anyone write (ADR-0029)")
        return self


class CognitoSettings(BaseSettings):
    """The user pool the API trusts (ADR-0029). Every field is required: read only in ``cognito`` mode."""

    model_config = SettingsConfigDict(env_file=".env", env_prefix="PLATFORM_COGNITO_", extra="ignore")

    region: str = Field(min_length=1)
    user_pool_id: str = Field(min_length=1)
    client_id: str = Field(min_length=1)
    # The managed login host, without scheme: <prefix>.auth.<region>.amazoncognito.com
    domain: str = Field(min_length=1)


@lru_cache
def get_settings() -> Settings:
    return Settings()


class LLMNotConfiguredError(RuntimeError):
    """The model API key is missing: set ``PLATFORM_VELUM_API_KEY`` in ``.env``."""


class VelumSettings(BaseSettings):
    """Velum Labs' Inkling API, OpenAI-compatible (corpus: ``sponsors/velum.md``).

    Only the key is required; the endpoint and model default to the hackathon's values. Only code
    that calls a model needs the key, so it lives apart from ``Settings`` and the API starts without it.
    """

    model_config = SettingsConfigDict(env_file=".env", env_prefix="PLATFORM_VELUM_", extra="ignore")

    api_key: SecretStr
    base_url: str = "https://inkling.velum.sh/v1"
    model: str = "inkling-2-mini"
    # Each attempt's timeout, in seconds; the SDK re-arms it on every retry.
    timeout_seconds: float = Field(default=120.0, gt=0)
    # Retries the OpenAI SDK makes on 408, 409, 429, 5xx and connection errors, with exponential
    # backoff that honours Retry-After. Any other 4xx fails at once.
    max_retries: int = Field(default=4, ge=0)
    # Times the agent asks the model again when its output fails validation.
    output_retries: int = Field(default=2, ge=0)


@lru_cache
def get_velum_settings() -> VelumSettings:
    """The Velum settings, or ``LLMNotConfiguredError`` naming the missing variable."""
    try:
        return VelumSettings()  # type: ignore[call-arg]  # api_key is read from the environment
    except ValidationError as exc:
        if not any(e["type"] == "missing" and e["loc"] == ("api_key",) for e in exc.errors()):
            raise  # a malformed value, such as a negative timeout: pydantic's message names it
        raise LLMNotConfiguredError(
            "PLATFORM_VELUM_API_KEY is not set: copy it from the participant platform (Cupones, Velum Labs) into .env"
        ) from exc


class ElevenLabsSettings(BaseSettings):
    """The ElevenLabs client (``platform_api.services.voice``). An empty key turns voice off:
    the factory then returns a client whose every call raises ``VoiceNotConfiguredError``.
    The key is stripped, so a blank or whitespace-only key also means voice is off.

    Concurrency defaults fit the free plan, the tightest the account has had: 4 Flash and
    8 speech-to-text, as its ``maximum-concurrent-requests`` headers said on 2026-12-06. The
    Creator plan allows 10 Flash and 20 speech-to-text (https://elevenlabs.io/docs/overview/models).
    """

    model_config = SettingsConfigDict(env_file=".env", env_prefix="ELEVENLABS_", extra="ignore")

    api_key: SecretStr = SecretStr("")
    base_url: str = "https://api.elevenlabs.io"
    tts_model: str = "eleven_flash_v2_5"
    stt_model: str = "scribe_v3"
    language_code: str = "es"
    output_format: str = "mp3_44100_128"
    max_chars: int = Field(default=5_000, gt=0)
    tts_concurrency: int = Field(default=4, gt=0)
    stt_concurrency: int = Field(default=8, gt=0)
    slot_timeout_s: float = Field(default=10.0, gt=0)
    connect_timeout_s: float = Field(default=5.0, gt=0)
    read_timeout_s: float = Field(default=240.0, gt=0)
    max_attempts: int = Field(default=3, ge=1)
    backoff_base_s: float = Field(default=0.5, gt=0)
    backoff_cap_s: float = Field(default=8.0, gt=0)

    @field_validator("api_key")
    @classmethod
    def _strip_key(cls, key: SecretStr) -> SecretStr:
        return SecretStr(key.get_secret_value().strip())


@lru_cache
def get_elevenlabs_settings() -> ElevenLabsSettings:
    return ElevenLabsSettings()
