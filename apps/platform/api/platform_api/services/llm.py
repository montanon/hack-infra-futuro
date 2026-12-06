"""Model access for our agents: OpenAI-compatible endpoints over the Responses API, through Pydantic AI.

Two endpoints are configured (ADR-0026, ADR-0035): Velum Labs' Inkling (``VelumSettings``) and OpenAI's
GPT-6 Luna (``OpenAISettings``); ``PLATFORM_LLM_PROVIDER`` picks one (``get_model_endpoint_settings``).
Every agent gets its model here, so retries, timeouts and fallbacks are decided once:

- Transient failures (408, 409, 429, 5xx, timeouts, dropped connections) are retried by the OpenAI
  SDK with exponential backoff that honours ``Retry-After``; any other 4xx fails at once.
- When fallback models are given, a request that still fails for one of those transient reasons
  moves on to the next model. A rejected request (bad key, bad input) fails instead: a fallback
  must not hide a misconfiguration.
- Output is a Pydantic model; output that fails validation is sent back to the model to fix.
- Responses are never stored server-side and no request continues a stored one
  (``previous_response_id``): each request carries its whole history. On a compatible server
  (Velum) no item ids or encrypted reasoning are sent back either, since only OpenAI implements them.

The caller owns the HTTP client and closes it, so no connection outlives its use::

    async with model_http_client() as client:
        agent = model_agent(get_model_endpoint_settings(), client, Footprint, "Extract the project's footprint.")
        footprint = (await agent.run(text)).output

``velum_model``, ``velum_agent`` and ``velum_http_client`` are the same calls typed for Velum's settings.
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
from pydantic_ai.models.openai import OpenAIResponsesModel, OpenAIResponsesModelSettings
from pydantic_ai.profiles.openai import OpenAIModelProfile
from pydantic_ai.providers.openai import OpenAIProvider
from pydantic_ai.providers.openai_compatible import OpenAICompatibleProvider

from platform_api.settings import ModelEndpointSettings, VelumSettings

# The failures a fallback model answers for: the endpoint is busy, down, unreachable or too slow (an HTTP
# timeout is a connection error; ModelRequestTimeout is Pydantic AI's own deadline). Rejections (401,
# 400, 404, quota, context too long) are not here, so they surface.
TRANSIENT_FAILURES = (
    ModelRateLimitError,
    ModelUnavailableError,
    ModelServerError,
    ModelConnectionError,
    ModelRequestTimeout,
)


def responses_model(
    settings: ModelEndpointSettings, http_client: httpx2.AsyncClient, fallbacks: Sequence[Model] = ()
) -> Model:
    """The endpoint's model over the Responses API, sending requests through ``http_client``.

    With ``fallbacks``, a ``FallbackModel`` that moves on to them, in order, when the endpoint still
    fails after its retries.
    """
    model_settings = OpenAIResponsesModelSettings(
        timeout=settings.timeout_seconds,
        max_retries=settings.max_retries,
        # Filings carry personal data, and nothing here continues a stored response.
        openai_store=False,
    )
    if settings.reasoning_effort is not None:
        model_settings["openai_reasoning_effort"] = settings.reasoning_effort
    if settings.provider == "openai":
        provider: OpenAIProvider | OpenAICompatibleProvider = OpenAIProvider(
            base_url=settings.base_url, api_key=settings.api_key, http_client=http_client
        )
        profile = None
    else:
        provider = OpenAICompatibleProvider(
            settings.provider, base_url=settings.base_url, api_key=settings.api_key, http_client=http_client
        )
        # Item ids and encrypted reasoning are OpenAI's own; a compatible server may reject them.
        model_settings["openai_send_reasoning_ids"] = False
        profile = OpenAIModelProfile(openai_supports_encrypted_reasoning_content=False)
    model = OpenAIResponsesModel(settings.model, provider=provider, profile=profile, settings=model_settings)
    return FallbackModel(model, *fallbacks, fallback_on=TRANSIENT_FAILURES) if fallbacks else model


def model_http_client() -> httpx2.AsyncClient:
    """A client for any endpoint, with Pydantic AI's connection limits; close it when done.

    It needs no key, so the app can open it at startup without one. Each request's timeout comes
    from the endpoint's ``timeout_seconds``, through the model's settings.
    """
    return create_async_httpx2_client()


def model_agent[OutputT](
    settings: ModelEndpointSettings,
    http_client: httpx2.AsyncClient,
    output_type: type[OutputT],
    instructions: str,
    *,
    fallbacks: Sequence[Model] = (),
) -> Agent[None, OutputT]:
    """An agent on the endpoint that returns a validated ``output_type``, sending through ``http_client``.

    In a route, take both from ``platform_api.api.llm`` (``VelumSettingsDep``, ``VelumClientDep``);
    elsewhere, ``get_model_endpoint_settings()`` (raises ``LLMNotConfiguredError`` without a key) and
    ``async with model_http_client() as client``.
    """
    return Agent(
        responses_model(settings, http_client, fallbacks),
        output_type=output_type,
        instructions=instructions,
        retries=AgentRetries(output=settings.output_retries),
    )


def velum_model(settings: VelumSettings, http_client: httpx2.AsyncClient, fallbacks: Sequence[Model] = ()) -> Model:
    """Inkling over the Responses API: ``responses_model`` with Velum's settings."""
    return responses_model(settings, http_client, fallbacks)


def velum_http_client() -> httpx2.AsyncClient:
    """``model_http_client``, under the name the app and the first agents use."""
    return model_http_client()


def velum_agent[OutputT](
    settings: VelumSettings,
    http_client: httpx2.AsyncClient,
    output_type: type[OutputT],
    instructions: str,
    *,
    fallbacks: Sequence[Model] = (),
) -> Agent[None, OutputT]:
    """An agent on Inkling: ``model_agent`` with Velum's settings."""
    return model_agent(settings, http_client, output_type, instructions, fallbacks=fallbacks)
