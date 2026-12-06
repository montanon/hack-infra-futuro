"""The two model endpoints (Velum, OpenAI) and the selector between them (ADR-0035), without the network."""

import json
from collections.abc import Iterator
from pathlib import Path

import httpx2
import pytest
from pydantic import ValidationError
from pydantic_ai import Agent

from platform_api.services.llm import model_agent, responses_model
from platform_api.settings import (
    LLMNotConfiguredError,
    OpenAISettings,
    SeiaEvaluatorSettings,
    VelumSettings,
    get_model_endpoint_settings,
    get_openai_settings,
    get_velum_settings,
)
from tests.platform.llm_wire import function_call
from tests.platform.test_llm import KEY, Footprint, Recorder, client_for, run_sync_event_loop

__all__ = ["run_sync_event_loop"]  # the autouse fixture, imported so it applies here too


@pytest.fixture(autouse=True)
def isolated_environment(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> Iterator[None]:
    monkeypatch.chdir(tmp_path)  # no .env here
    for variable in ("PLATFORM_LLM_PROVIDER", "PLATFORM_VELUM_API_KEY", "PLATFORM_OPENAI_API_KEY"):
        monkeypatch.delenv(variable, raising=False)
    get_velum_settings.cache_clear()
    get_openai_settings.cache_clear()
    yield
    get_velum_settings.cache_clear()
    get_openai_settings.cache_clear()


def openai_settings(**overrides: object) -> OpenAISettings:
    return OpenAISettings(api_key=KEY, _env_file=None, **overrides)  # type: ignore[arg-type,call-arg]  # str coerces to SecretStr; _env_file is pydantic-settings' init kwarg


# ── OpenAI: GPT-6 Luna over the Responses API ──────────────────────────────────


def test_openai_defaults_are_gpt_6_luna_with_long_attempts_and_one_retry() -> None:
    settings = openai_settings()

    assert settings.base_url == "https://api.openai.com/v1"
    assert settings.model == "gpt-6-luna"
    assert settings.timeout_seconds == 900
    assert settings.max_retries == 1
    assert settings.reasoning_effort == "medium"


def test_openai_requests_go_to_the_responses_api_with_the_reasoning_effort_and_nothing_stored() -> None:
    recorder = Recorder(iter([function_call('{"comuna": "Quilicura", "hectares": 3}', model="gpt-6-luna")]))
    agent = model_agent(openai_settings(reasoning_effort="high"), client_for(recorder), Footprint, "Extract it.")

    assert agent.run_sync("Quilicura, 3 ha").output == Footprint(comuna="Quilicura", hectares=3)

    (request,) = recorder.requests
    body = json.loads(request.content)
    assert str(request.url) == "https://api.openai.com/v1/responses"
    assert request.headers["authorization"] == f"Bearer {KEY}"
    assert body["model"] == "gpt-6-luna"
    assert body["reasoning"]["effort"] == "high"
    assert body["store"] is False
    assert "previous_response_id" not in body


def test_an_unset_reasoning_effort_leaves_the_model_default() -> None:
    recorder = Recorder(iter([function_call('{"comuna": "Quilicura", "hectares": 3}', model="gpt-6-luna")]))
    Agent(
        responses_model(openai_settings(reasoning_effort=None), client_for(recorder)), output_type=Footprint
    ).run_sync("?")

    assert "effort" not in json.loads(recorder.requests[0].content).get("reasoning", {})


def test_openai_transport_retries_stop_at_its_max_retries() -> None:
    recorder = Recorder(iter([httpx2.Response(503, headers={"retry-after-ms": "1"}, json={}) for _ in range(5)]))

    with pytest.raises(Exception, match="503"):
        Agent(responses_model(openai_settings(), client_for(recorder))).run_sync("hi")
    assert len(recorder.requests) == 2


# ── The selector ────────────────────────────────────────────────────────────────


def test_the_default_provider_is_velum(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("PLATFORM_VELUM_API_KEY", KEY)

    assert isinstance(get_model_endpoint_settings(), VelumSettings)


def test_provider_openai_selects_the_openai_endpoint(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("PLATFORM_LLM_PROVIDER", "openai")
    monkeypatch.setenv("PLATFORM_OPENAI_API_KEY", KEY)
    monkeypatch.setenv("PLATFORM_OPENAI_REASONING_EFFORT", "low")

    selected = get_model_endpoint_settings()

    assert isinstance(selected, OpenAISettings)
    assert selected.reasoning_effort == "low"
    assert KEY not in repr(selected)


def test_an_unknown_provider_is_rejected(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("PLATFORM_LLM_PROVIDER", "anthropic")

    with pytest.raises(ValidationError, match="provider"):
        get_model_endpoint_settings()


@pytest.mark.parametrize("value", [None, ""], ids=["unset", "blank"])
def test_a_missing_openai_key_raises_a_named_error(monkeypatch: pytest.MonkeyPatch, value: str | None) -> None:
    monkeypatch.setenv("PLATFORM_LLM_PROVIDER", "openai")
    if value is not None:
        monkeypatch.setenv("PLATFORM_OPENAI_API_KEY", value)

    with pytest.raises(LLMNotConfiguredError, match="PLATFORM_OPENAI_API_KEY"):
        get_model_endpoint_settings()


# ── The evaluator's run limits ──────────────────────────────────────────────────


def test_the_evaluator_run_is_capped_at_three_million_tokens_by_default() -> None:
    limits = SeiaEvaluatorSettings(_env_file=None)  # type: ignore[call-arg]  # _env_file is pydantic-settings' init kwarg

    assert limits.max_total_tokens == 3_000_000
    assert limits.max_request_input_tokens <= 922_000
    assert limits.transport_max_retries == 1


@pytest.mark.parametrize(
    ("variable", "value"),
    [
        ("PLATFORM_SEIA_EVALUATOR_MAX_REQUEST_INPUT_TOKENS", "922001"),
        ("PLATFORM_SEIA_EVALUATOR_TRANSPORT_MAX_RETRIES", "2"),
        ("PLATFORM_SEIA_EVALUATOR_MAX_TOTAL_TOKENS", "0"),
    ],
)
def test_evaluator_limits_out_of_range_are_rejected(monkeypatch: pytest.MonkeyPatch, variable: str, value: str) -> None:
    monkeypatch.setenv(variable, value)

    with pytest.raises(ValidationError, match=variable.removeprefix("PLATFORM_SEIA_EVALUATOR_").lower()):
        SeiaEvaluatorSettings()
