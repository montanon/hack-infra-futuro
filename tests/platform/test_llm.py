"""The model layer: config, retries, fallback and typed output, all without the network.

Inkling is reached through a mocked HTTP transport that speaks OpenAI's Responses wire format, so these
tests exercise the real provider, SDK retries and Pydantic AI parsing. The OpenAI endpoint and the
provider selector are in ``test_llm_endpoints.py``.
"""

import asyncio
import json
from collections.abc import Callable, Iterator
from pathlib import Path

import httpx2
import pytest
from pydantic import BaseModel, ValidationError
from pydantic_ai import Agent
from pydantic_ai.exceptions import ModelHTTPError
from pydantic_ai.messages import ModelMessage, ModelResponse, TextPart, ToolCallPart
from pydantic_ai.models import create_async_httpx2_client
from pydantic_ai.models.function import AgentInfo, FunctionModel

from platform_api.services.llm import velum_agent, velum_model
from platform_api.settings import LLMNotConfiguredError, VelumSettings, get_velum_settings
from tests.platform.llm_wire import function_call, responses_body

KEY = "rk_test_not_a_real_key"
Handler = Callable[[httpx2.Request], httpx2.Response]


class Footprint(BaseModel):
    comuna: str
    hectares: float


@pytest.fixture(autouse=True)
def run_sync_event_loop() -> Iterator[None]:
    """``run_sync`` creates an event loop, sets it as current and never closes it; a loop left for the
    garbage collector raises a ResourceWarning in whatever test runs then. Give it one we close."""
    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)
    yield
    asyncio.set_event_loop(None)
    loop.close()


@pytest.fixture
def settings() -> VelumSettings:
    return VelumSettings(api_key=KEY, max_retries=2, _env_file=None)  # type: ignore[arg-type,call-arg]  # str coerces to SecretStr; _env_file is pydantic-settings' init kwarg


def text_completion(text: str) -> httpx2.Response:
    message = {
        "type": "message",
        "id": "msg_1",
        "role": "assistant",
        "status": "completed",
        "content": [{"type": "output_text", "text": text, "annotations": []}],
    }
    return responses_body([message])


def unavailable() -> httpx2.Response:
    # retry-after-ms keeps the SDK's backoff to a millisecond, and proves it honours the header.
    return httpx2.Response(503, headers={"retry-after-ms": "1"}, json={"error": {"message": "overloaded"}})


class Recorder:
    """A transport handler that replays scripted responses and records each request."""

    def __init__(self, responses: Iterator[httpx2.Response]) -> None:
        self.responses = responses
        self.requests: list[httpx2.Request] = []

    def __call__(self, request: httpx2.Request) -> httpx2.Response:
        self.requests.append(request)
        return next(self.responses)


def unreachable_transport(request: httpx2.Request) -> httpx2.Response:
    raise AssertionError(f"the model was overridden; nothing should reach {request.url}")


def client_for(handler: Handler) -> httpx2.AsyncClient:
    return create_async_httpx2_client(transport=httpx2.MockTransport(handler))


def text_agent(settings: VelumSettings, handler: Handler, **kwargs: object) -> Agent[None, str]:
    return Agent(velum_model(settings, client_for(handler), **kwargs))  # type: ignore[arg-type]  # only fallbacks is passed


# ── Configuration ───────────────────────────────────────────────────────────────


def test_missing_key_raises_a_named_error(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.delenv("PLATFORM_VELUM_API_KEY", raising=False)
    monkeypatch.chdir(tmp_path)  # no .env here
    get_velum_settings.cache_clear()
    with pytest.raises(LLMNotConfiguredError, match="PLATFORM_VELUM_API_KEY"):
        get_velum_settings()
    get_velum_settings.cache_clear()


def test_key_is_read_from_the_environment_and_never_shown(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setenv("PLATFORM_VELUM_API_KEY", KEY)
    monkeypatch.chdir(tmp_path)
    get_velum_settings.cache_clear()
    loaded = get_velum_settings()
    get_velum_settings.cache_clear()
    assert loaded.api_key.get_secret_value() == KEY
    assert KEY not in repr(loaded)
    assert KEY not in str(loaded.model_dump())
    assert loaded.base_url == "https://inkling.velum.sh/v1"
    assert loaded.model == "inkling-2-mini"


@pytest.mark.parametrize(
    ("variable", "value"),
    [
        ("PLATFORM_VELUM_MAX_RETRIES", "-1"),
        ("PLATFORM_VELUM_TIMEOUT_SECONDS", "0"),
        ("PLATFORM_VELUM_OUTPUT_RETRIES", "-2"),
    ],
)
def test_out_of_range_values_are_rejected_by_name(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, variable: str, value: str
) -> None:
    monkeypatch.setenv("PLATFORM_VELUM_API_KEY", KEY)
    monkeypatch.setenv(variable, value)
    monkeypatch.chdir(tmp_path)
    get_velum_settings.cache_clear()
    with pytest.raises(ValidationError, match=variable.removeprefix("PLATFORM_VELUM_").lower()):
        get_velum_settings()
    get_velum_settings.cache_clear()


# ── The wire: endpoint, auth, model ─────────────────────────────────────────────


def test_requests_go_to_the_responses_api_with_bearer_key_and_model(settings: VelumSettings) -> None:
    recorder = Recorder(iter([text_completion("OK")]))
    result = text_agent(settings, recorder).run_sync("Reply with exactly: OK")

    assert result.output == "OK"
    (request,) = recorder.requests
    assert str(request.url) == "https://inkling.velum.sh/v1/responses"
    assert request.headers["authorization"] == f"Bearer {KEY}"
    assert json.loads(request.content)["model"] == "inkling-2-mini"


def test_velum_gets_no_openai_only_features(settings: VelumSettings) -> None:
    """No stored responses, no continuation of one, no encrypted reasoning, no item ids sent back."""
    recorder = Recorder(iter([function_call("{}"), function_call('{"comuna": "Quilicura", "hectares": 3}')]))
    agent = Agent(velum_model(settings, client_for(recorder)), output_type=Footprint)

    agent.run_sync("Quilicura, 3 ha")

    first, retry = (json.loads(request.content) for request in recorder.requests)
    for body in (first, retry):
        assert body["store"] is False
        assert "previous_response_id" not in body
        assert "include" not in body
        assert "reasoning" not in body
    assert all("id" not in item for item in retry["input"] if item.get("type") == "function_call")


# ── Retries ─────────────────────────────────────────────────────────────────────


@pytest.mark.parametrize("status", [429, 500, 502, 503])
def test_transient_failures_are_retried(settings: VelumSettings, status: int) -> None:
    failure = httpx2.Response(status, headers={"retry-after-ms": "1"}, json={"error": {"message": "try later"}})
    recorder = Recorder(iter([failure, failure, text_completion("OK")]))

    assert text_agent(settings, recorder).run_sync("hi").output == "OK"
    assert len(recorder.requests) == 3


def test_retries_stop_at_max_retries(settings: VelumSettings) -> None:
    recorder = Recorder(iter([unavailable() for _ in range(10)]))

    with pytest.raises(ModelHTTPError) as caught:
        text_agent(settings, recorder).run_sync("hi")
    assert caught.value.status_code == 503
    assert len(recorder.requests) == 1 + settings.max_retries


@pytest.mark.parametrize("status", [400, 401, 403, 404, 422])
def test_client_errors_fail_at_once(settings: VelumSettings, status: int) -> None:
    recorder = Recorder(iter([httpx2.Response(status, json={"error": {"message": "no"}})]))

    with pytest.raises(ModelHTTPError) as caught:
        text_agent(settings, recorder).run_sync("hi")
    assert caught.value.status_code == status
    assert len(recorder.requests) == 1


def test_dropped_connections_are_retried(settings: VelumSettings) -> None:
    calls = 0

    def flaky(request: httpx2.Request) -> httpx2.Response:
        nonlocal calls
        calls += 1
        if calls == 1:
            raise httpx2.ConnectError("connection reset", request=request)
        return text_completion("OK")

    assert text_agent(settings, flaky).run_sync("hi").output == "OK"
    assert calls == 2


def test_timeouts_are_retried(settings: VelumSettings) -> None:
    calls = 0

    def slow_then_fine(request: httpx2.Request) -> httpx2.Response:
        nonlocal calls
        calls += 1
        if calls == 1:
            raise httpx2.ReadTimeout("read timed out", request=request)
        return text_completion("OK")

    assert text_agent(settings, slow_then_fine).run_sync("hi").output == "OK"
    assert calls == 2


# ── Fallback ────────────────────────────────────────────────────────────────────


def test_fallback_answers_when_velum_stays_down(settings: VelumSettings) -> None:
    recorder = Recorder(iter([unavailable() for _ in range(10)]))

    def backup(_messages: list[ModelMessage], _info: AgentInfo) -> ModelResponse:
        return ModelResponse(parts=[TextPart("from the fallback")])

    agent = text_agent(settings, recorder, fallbacks=[FunctionModel(backup)])

    assert agent.run_sync("hi").output == "from the fallback"
    assert len(recorder.requests) == 1 + settings.max_retries


def test_fallback_answers_when_velum_is_unreachable(settings: VelumSettings) -> None:
    def unreachable(request: httpx2.Request) -> httpx2.Response:
        raise httpx2.ConnectError("no route to host", request=request)

    def backup(_messages: list[ModelMessage], _info: AgentInfo) -> ModelResponse:
        return ModelResponse(parts=[TextPart("from the fallback")])

    agent = text_agent(settings, unreachable, fallbacks=[FunctionModel(backup)])

    assert agent.run_sync("hi").output == "from the fallback"


@pytest.mark.parametrize("status", [400, 401, 404])
def test_rejections_surface_instead_of_falling_back(settings: VelumSettings, status: int) -> None:
    def backup(_messages: list[ModelMessage], _info: AgentInfo) -> ModelResponse:
        raise AssertionError("a rejected request must not reach the fallback")

    recorder = Recorder(iter([httpx2.Response(status, json={"error": {"message": "no"}})]))
    agent = text_agent(settings, recorder, fallbacks=[FunctionModel(backup)])

    with pytest.raises(ModelHTTPError) as caught:
        agent.run_sync("hi")
    assert caught.value.status_code == status


def test_fallback_is_not_used_when_velum_answers(settings: VelumSettings) -> None:
    def backup(_messages: list[ModelMessage], _info: AgentInfo) -> ModelResponse:
        raise AssertionError("the fallback must not be called")

    agent = text_agent(settings, Recorder(iter([text_completion("OK")])), fallbacks=[FunctionModel(backup)])

    assert agent.run_sync("hi").output == "OK"


# ── Typed output ────────────────────────────────────────────────────────────────


def test_structured_output_arrives_as_a_validated_model(settings: VelumSettings) -> None:
    recorder = Recorder(iter([function_call('{"comuna": "Quilicura", "hectares": 12.5}')]))
    agent = Agent(velum_model(settings, client_for(recorder)), output_type=Footprint)

    assert agent.run_sync("Where is it, and how big?").output == Footprint(comuna="Quilicura", hectares=12.5)


def test_invalid_output_is_sent_back_and_corrected(settings: VelumSettings) -> None:
    attempts: list[str] = []

    def model(_messages: list[ModelMessage], info: AgentInfo) -> ModelResponse:
        name = info.output_tools[0].name
        args = (
            '{"comuna": "Quilicura", "hectares": "a lot"}' if not attempts else '{"comuna": "Quilicura", "hectares": 3}'
        )
        attempts.append(args)
        return ModelResponse(parts=[ToolCallPart(name, args)])

    agent = velum_agent(settings, client_for(unreachable_transport), Footprint, "Extract the project's footprint.")
    with agent.override(model=FunctionModel(model)):
        result = agent.run_sync("Quilicura, 3 ha")

    assert result.output == Footprint(comuna="Quilicura", hectares=3)
    assert len(attempts) == 2


def test_output_gives_up_after_output_retries(settings: VelumSettings) -> None:
    attempts = 0

    def model(_messages: list[ModelMessage], info: AgentInfo) -> ModelResponse:
        nonlocal attempts
        attempts += 1
        return ModelResponse(parts=[ToolCallPart(info.output_tools[0].name, '{"comuna": 1}')])

    agent = velum_agent(settings, client_for(unreachable_transport), Footprint, "Extract the project's footprint.")
    with agent.override(model=FunctionModel(model)), pytest.raises(Exception, match="retries"):
        agent.run_sync("?")

    assert attempts == 1 + settings.output_retries
