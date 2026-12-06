"""Runtime configuration, read from the environment (or a local ``.env`` that is never committed).

The database connection is configured in ``hif_db.settings`` (``DB_*``), shared by every app.
"""

import os
from functools import lru_cache
from typing import ClassVar, Literal, Self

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
    """The selected model endpoint's API key is missing, e.g. ``PLATFORM_VELUM_API_KEY`` in ``.env``."""


LLMProvider = Literal["velum", "openai"]
# The values of the Responses API's ``reasoning.effort``; which ones a model takes is on its model page.
ReasoningEffort = Literal["none", "minimal", "low", "medium", "high", "xhigh", "max"]


class LLMSettings(BaseSettings):
    """Which model endpoint agents use (ADR-0035): ``PLATFORM_LLM_PROVIDER``, ``velum`` or ``openai``."""

    model_config = SettingsConfigDict(env_file=".env", env_prefix="PLATFORM_LLM_", extra="ignore")

    provider: LLMProvider = "velum"


class ModelEndpointSettings(BaseSettings):
    """One OpenAI-compatible endpoint reached over the Responses API (ADR-0035).

    Only the key is required. Only code that calls a model needs it, so endpoints live apart from
    ``Settings`` and the API starts without a key. Each subclass names its provider and env prefix.
    """

    provider: ClassVar[LLMProvider]

    # An empty key (a blank line copied from .env.sample) counts as missing.
    api_key: SecretStr = Field(min_length=1)
    base_url: str
    model: str
    # Each attempt's timeout, in seconds; the SDK re-arms it on every retry.
    timeout_seconds: float = Field(default=120.0, gt=0)
    # Retries the OpenAI SDK makes on 408, 409, 429, 5xx and connection errors, with exponential
    # backoff that honours Retry-After. Any other 4xx fails at once.
    max_retries: int = Field(default=4, ge=0)
    # Times the agent asks the model again when its output fails validation.
    output_retries: int = Field(default=2, ge=0)
    # Sent as ``reasoning.effort`` when set; unset leaves the model's default.
    reasoning_effort: ReasoningEffort | None = None


class VelumSettings(ModelEndpointSettings):
    """Velum Labs' Inkling API, OpenAI-compatible (corpus: ``sponsors/velum.md``), with the hackathon's defaults."""

    model_config = SettingsConfigDict(env_file=".env", env_prefix="PLATFORM_VELUM_", extra="ignore")
    provider: ClassVar[LLMProvider] = "velum"

    base_url: str = "https://inkling.velum.sh/v1"
    model: str = "inkling-2-mini"


class OpenAISettings(ModelEndpointSettings):
    """OpenAI's API with GPT-6 Luna (https://developers.openai.com/api/docs/models/gpt-6-luna, ADR-0035).

    The defaults suit long single calls: a 15-minute attempt and one transport retry.
    """

    model_config = SettingsConfigDict(env_file=".env", env_prefix="PLATFORM_OPENAI_", extra="ignore")
    provider: ClassVar[LLMProvider] = "openai"

    base_url: str = "https://api.openai.com/v1"
    model: str = "gpt-6-luna"
    timeout_seconds: float = Field(default=900.0, gt=0)
    max_retries: int = Field(default=1, ge=0)
    reasoning_effort: ReasoningEffort | None = "medium"


def _endpoint_settings[EndpointT: ModelEndpointSettings](cls: type[EndpointT], hint: str) -> EndpointT:
    """``cls`` read from the environment, or ``LLMNotConfiguredError`` naming its missing key."""
    try:
        return cls()  # type: ignore[call-arg]  # api_key is read from the environment
    except ValidationError as exc:
        if not any(e["loc"] == ("api_key",) and e["type"] in ("missing", "too_short") for e in exc.errors()):
            raise  # a malformed value, such as a negative timeout: pydantic's message names it
        variable = f"{cls.model_config.get('env_prefix', '')}API_KEY"
        raise LLMNotConfiguredError(f"{variable} is not set: {hint}") from exc


@lru_cache
def get_velum_settings() -> VelumSettings:
    """The Velum settings, or ``LLMNotConfiguredError`` naming the missing variable."""
    return _endpoint_settings(VelumSettings, "copy it from the participant platform (Cupones, Velum Labs) into .env")


@lru_cache
def get_openai_settings() -> OpenAISettings:
    """The OpenAI settings, or ``LLMNotConfiguredError`` naming the missing variable."""
    return _endpoint_settings(OpenAISettings, "put an OpenAI API key in .env (in AWS: secret hif/openai-api-key)")


def get_model_endpoint_settings() -> ModelEndpointSettings:
    """The endpoint ``PLATFORM_LLM_PROVIDER`` selects (``velum`` by default)."""
    provider = LLMSettings().provider
    return get_openai_settings() if provider == "openai" else get_velum_settings()


class SeiaEvaluatorSettings(BaseSettings):
    """Hard limits on one SEIA evaluator run, so a looping or stalled model stops (ADR-0035).

    Exceeding the token cap ends the run with ``UsageLimitExceeded``; the run deadline with
    ``TimeoutError``. Neither is retried.
    """

    model_config = SettingsConfigDict(env_file=".env", env_prefix="PLATFORM_SEIA_EVALUATOR_", extra="ignore")

    # Input + output (reasoning included) of every request of one run, output retries included.
    max_total_tokens: int = Field(default=3_000_000, gt=0)
    # One request's input. GPT-6 Luna accepts at most 922,000 input tokens.
    max_request_input_tokens: int = Field(default=900_000, gt=0, le=922_000)
    # Each attempt's timeout and the SDK's transport retries, replacing the endpoint's own values:
    # a transport retry is billed but never counted by the token cap, so there is at most one.
    request_timeout_seconds: float = Field(default=900.0, gt=0)
    transport_max_retries: int = Field(default=1, ge=0, le=1)
    # The whole run, every request and retry included.
    run_timeout_seconds: float = Field(default=3600.0, gt=0)


@lru_cache
def get_seia_evaluator_settings() -> SeiaEvaluatorSettings:
    return SeiaEvaluatorSettings()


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


class ObserverKeyNotConfiguredError(RuntimeError):
    """``PLATFORM_OBSERVER_KEY`` is unset: observations are filed without a filer key, and give no standing."""


class ObserverKeySettings(BaseSettings):
    """The key of the filer hash on citizen observations (HIF-214, ADR-0037): a server secret, so the stored
    hash cannot be recomputed from a Cognito subject without it. Read at each use; never logged."""

    model_config = SettingsConfigDict(env_file=".env", env_prefix="PLATFORM_", extra="ignore")

    observer_key: SecretStr = Field(min_length=32)


def observer_key() -> bytes:
    """The filer-hash key, or ``ObserverKeyNotConfiguredError`` when the server has none."""
    try:
        settings = ObserverKeySettings()  # type: ignore[call-arg]  # observer_key is read from the environment
        return settings.observer_key.get_secret_value().encode()
    except ValidationError as exc:
        raise ObserverKeyNotConfiguredError("PLATFORM_OBSERVER_KEY is not set (32 characters or more)") from exc
