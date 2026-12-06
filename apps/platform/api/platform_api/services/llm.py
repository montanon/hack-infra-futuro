"""Model access for our agents: Velum Labs' Inkling over its OpenAI-compatible API, through Pydantic AI.

Every agent gets its model here, so retries, timeouts and fallbacks are decided once:

- Transient failures (408, 409, 429, 5xx, timeouts, dropped connections) are retried by the OpenAI
  SDK with exponential backoff that honours ``Retry-After``; any other 4xx fails at once.
- When fallback models are given, a request that still fails for one of those transient reasons
  moves on to the next model. A rejected request (bad key, bad input) fails instead: a fallback
  must not hide a misconfiguration.
- Output is a Pydantic model; output that fails validation is sent back to the model to fix.

The caller owns the HTTP client and closes it, so no connection outlives its use::

    async with velum_http_client() as client:
        agent = velum_agent(settings, client, Footprint, "Extract the project's footprint.")
        footprint = (await agent.run(text)).output

In the API, the app opens one client for its lifetime (``platform_api.main``) and routes take it,
with the settings, from ``platform_api.api.llm`` (``VelumClientDep``, ``VelumSettingsDep``). Tests replace the model
with ``agent.override(model=FunctionModel(...))`` or a mocked transport and never touch the network.
"""

from collections.abc import Sequence

import httpx2
from pydantic_ai import Agent, AgentRetries
from pydantic_ai.exceptions import (
    ModelConnectionError,
    ModelRateLimitError,
    ModelRequestTimeout,
    ModelServerError,
    ModelUnavailableError,
)
from pydantic_ai.models import Model, create_async_httpx2_client
from pydantic_ai.models.fallback import FallbackModel
from pydantic_ai.models.openai import OpenAIChatModel
from pydantic_ai.providers.openai_compatible import OpenAICompatibleProvider
from pydantic_ai.settings import ModelSettings

from platform_api.settings import VelumSettings

PROVIDER_NAME = "velum"

# The failures a fallback model answers for: Velum is busy, down, unreachable or too slow (an HTTP
# timeout is a connection error; ModelRequestTimeout is Pydantic AI's own deadline). Rejections (401,
# 400, 404, quota, context too long) are not here, so they surface.
TRANSIENT_FAILURES = (
    ModelRateLimitError,
    ModelUnavailableError,
    ModelServerError,
    ModelConnectionError,
    ModelRequestTimeout,
)


def velum_model(settings: VelumSettings, http_client: httpx2.AsyncClient, fallbacks: Sequence[Model] = ()) -> Model:
    """Inkling over Chat Completions, sending requests through ``http_client``.

    With ``fallbacks``, a ``FallbackModel`` that moves on to them, in order, when Inkling still fails
    after its retries. Chat Completions rather than the Responses API: Pydantic AI's Responses model
    relies on OpenAI-only features (stored responses, encrypted reasoning) a compatible server may lack.
    """
    provider = OpenAICompatibleProvider(
        PROVIDER_NAME,
        base_url=settings.base_url,
        api_key=settings.api_key,
        http_client=http_client,
    )
    model = OpenAIChatModel(
        settings.model,
        provider=provider,
        settings=ModelSettings(timeout=settings.timeout_seconds, max_retries=settings.max_retries),
    )
    return FallbackModel(model, *fallbacks, fallback_on=TRANSIENT_FAILURES) if fallbacks else model


def velum_http_client() -> httpx2.AsyncClient:
    """A client for Velum with Pydantic AI's connection limits; close it when done.

    It needs no key, so the app can open it at startup without one. Each request's timeout comes
    from ``VelumSettings.timeout_seconds``, through the model's settings.
    """
    return create_async_httpx2_client()


def velum_agent[OutputT](
    settings: VelumSettings,
    http_client: httpx2.AsyncClient,
    output_type: type[OutputT],
    instructions: str,
    *,
    fallbacks: Sequence[Model] = (),
) -> Agent[None, OutputT]:
    """An agent on Inkling that returns a validated ``output_type``, sending through ``http_client``.

    In a route, take both from ``platform_api.api.llm`` (``VelumSettingsDep``, ``VelumClientDep``);
    elsewhere, ``get_velum_settings()`` (raises ``LLMNotConfiguredError`` without a key) and
    ``async with velum_http_client() as client``.
    """
    return Agent(
        velum_model(settings, http_client, fallbacks),
        output_type=output_type,
        instructions=instructions,
        retries=AgentRetries(output=settings.output_retries),
    )
