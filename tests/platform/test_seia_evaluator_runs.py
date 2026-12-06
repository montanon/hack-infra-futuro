"""Limits, run records and the command line of the SEIA evaluator, with scripted models: no network."""

import asyncio
import json
from pathlib import Path
from typing import Any

import httpx2
import pydantic_ai.models
import pytest
from pydantic_ai import UnexpectedModelBehavior, UsageLimitExceeded
from pydantic_ai.exceptions import ModelHTTPError, UsageLimitUnavailableWarning
from pydantic_ai.messages import ModelMessage, ModelResponse, ToolCallPart, UserPromptPart
from pydantic_ai.models import create_async_httpx2_client
from pydantic_ai.models.function import AgentInfo, FunctionModel
from pydantic_ai.usage import RequestUsage

from platform_api.services.seia_evaluator import run_round_one as round_one_cli
from platform_api.services.seia_evaluator.evaluation_contracts import (
    FilingSection,
    RoundOneEvaluation,
    RoundOneRequest,
)
from platform_api.services.seia_evaluator.filing_dedupe import InputVariant
from platform_api.services.seia_evaluator.run_record import RunRecord
from platform_api.services.seia_evaluator.seia_evaluator_agent import (
    ROUND_ONE_OUTPUT_TOOL,
    evaluate_round_one,
    round_one_agent,
)
from platform_api.settings import SeiaEvaluatorSettings
from tests.platform.seia_evaluator_support import (
    Args,
    Script,
    Step,
    call,
    evaluator_limits,
    project,
    round_one_args,
    round_one_request,
    unreachable_client,
    velum_settings,
)

pytestmark = pytest.mark.anyio


@pytest.fixture
def anyio_backend() -> str:
    return "asyncio"


@pytest.fixture(autouse=True)
def block_model_requests(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(pydantic_ai.models, "ALLOW_MODEL_REQUESTS", False)


def costly(args: Args, *, input_tokens: int, output_tokens: int) -> Step:
    """An output-tool call that reports the given usage."""

    def step(_messages: list[ModelMessage], _info: AgentInfo) -> ModelResponse:
        return ModelResponse(
            parts=[ToolCallPart(ROUND_ONE_OUTPUT_TOOL, args)],
            usage=RequestUsage(input_tokens=input_tokens, output_tokens=output_tokens),
            finish_reason="tool_call",
        )

    return step


async def run_round_one(
    script: Script,
    *,
    limits: SeiaEvaluatorSettings | None = None,
    request: RoundOneRequest | None = None,
    input_variant: InputVariant = InputVariant.FULL,
    record: RunRecord | None = None,
) -> RoundOneEvaluation:
    with round_one_agent.override(model=script.model):
        return await evaluate_round_one(
            request or round_one_request(),
            velum_settings(),
            unreachable_client(),
            limits=limits or evaluator_limits(),
            input_variant=input_variant,
            record=record,
            context_packs=(),
        )


# ── Limits ──────────────────────────────────────────────────────────────────────


def test_the_limits_built_for_tests_ignore_the_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("PLATFORM_SEIA_EVALUATOR_MAX_TOTAL_TOKENS", "5")

    assert evaluator_limits().max_total_tokens == 3_000_000


async def test_the_run_stops_with_a_typed_error_once_retries_pass_the_total_token_cap() -> None:
    """Two invalid answers of 1.05M tokens each fit the 3M cap; the third passes it, and nothing retries."""
    invalid = costly(round_one_args(2), input_tokens=850_000, output_tokens=200_000)
    script = Script(invalid, invalid, invalid, invalid)

    with pytest.raises(UsageLimitExceeded, match="total_tokens_limit of 3000000"):
        await run_round_one(script)

    assert len(script.turns) == 3


async def test_the_request_that_trips_a_usage_limit_is_recorded() -> None:
    invalid = costly(round_one_args(2), input_tokens=850_000, output_tokens=200_000)
    record = RunRecord()

    with pytest.raises(UsageLimitExceeded):
        await run_round_one(Script(invalid, invalid, invalid, invalid), record=record)

    assert len(record.requests) == record.usage.requests == 3
    assert record.requests[-1].input_tokens == 850_000


async def test_a_single_request_over_the_input_limit_is_recorded() -> None:
    record = RunRecord()

    with pytest.raises(UsageLimitExceeded):
        await run_round_one(Script(costly(round_one_args(1), input_tokens=900_001, output_tokens=10)), record=record)

    ((request),) = record.requests
    assert request.input_tokens == 900_001


async def test_one_request_over_the_input_limit_ends_the_run() -> None:
    script = Script(costly(round_one_args(1), input_tokens=900_001, output_tokens=10))

    with pytest.raises(UsageLimitExceeded, match="per_request_input_tokens_limit"):
        await run_round_one(script)


async def test_round_one_allows_one_request_plus_the_output_retries() -> None:
    script = Script(call(ROUND_ONE_OUTPUT_TOOL, round_one_args(2)))

    with pytest.raises(UnexpectedModelBehavior):
        await run_round_one(script)

    assert len(script.turns) == 1 + velum_settings().output_retries


async def test_the_run_deadline_ends_a_stalled_run() -> None:
    async def stalled(_messages: list[ModelMessage], _info: AgentInfo) -> ModelResponse:
        await asyncio.sleep(5)
        raise AssertionError("the deadline should have cancelled this request")

    with round_one_agent.override(model=FunctionModel(stalled)), pytest.raises(TimeoutError):
        await evaluate_round_one(
            round_one_request(),
            velum_settings(),
            unreachable_client(),
            limits=evaluator_limits(run_timeout_seconds=0.05),
            context_packs=(),
        )


async def test_the_evaluator_makes_one_transport_retry_whatever_the_endpoint_allows(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(pydantic_ai.models, "ALLOW_MODEL_REQUESTS", True)
    attempts: list[httpx2.Request] = []

    def unavailable(request: httpx2.Request) -> httpx2.Response:
        attempts.append(request)
        return httpx2.Response(503, headers={"retry-after-ms": "1"}, json={"error": {"message": "overloaded"}})

    client = create_async_httpx2_client(transport=httpx2.MockTransport(unavailable))
    settings = velum_settings()
    assert settings.max_retries == 4

    with pytest.raises(ModelHTTPError):
        await evaluate_round_one(round_one_request(), settings, client, limits=evaluator_limits(), context_packs=())

    assert len(attempts) == 2
    assert str(attempts[0].url).endswith("/responses")


# ── The run record ──────────────────────────────────────────────────────────────


async def test_the_record_holds_usage_finish_reason_time_and_input_size() -> None:
    record = RunRecord()
    script = Script(costly(round_one_args(1), input_tokens=1_000, output_tokens=200))

    await run_round_one(script, record=record)

    assert record.usage.requests == 1
    assert record.usage.input_tokens == 1_000
    ((request),) = record.requests
    assert (request.finish_reason, request.input_tokens, request.output_tokens) == ("tool_call", 1_000, 200)
    assert request.seconds >= 0
    assert record.input_before is not None
    assert record.input_before == record.input_after


async def test_a_failed_run_still_records_what_it_spent() -> None:
    record = RunRecord()
    script = Script(costly(round_one_args(2), input_tokens=100, output_tokens=10))

    with pytest.raises(UnexpectedModelBehavior):
        await run_round_one(script, record=record)

    assert record.usage.requests == 3
    assert record.usage.input_tokens == 300
    assert len(record.requests) == 3


async def test_the_dedupe_variant_sends_the_filing_without_its_repeats() -> None:
    repeated = "Los generadores de respaldo funcionan solo ante cortes de energía."
    request = RoundOneRequest(
        project=project(),
        filing=[
            FilingSection(chapter="Capítulo 1", text=f"[página 3]\n{repeated}"),
            FilingSection(chapter="Ficha resumen", text=f"[página 1]\n{repeated}"),
        ],
    )
    record = RunRecord()
    script = Script(call(ROUND_ONE_OUTPUT_TOOL, round_one_args(1)))

    await run_round_one(script, request=request, input_variant=InputVariant.DEDUPE, record=record)

    (prompt,) = [p.content for p in script.last_request_parts(0) if isinstance(p, UserPromptPart)]
    assert str(prompt).count(repeated) == 1
    assert "[repetido de Capítulo 1, p. 3]" in str(prompt)
    assert record.input_before is not None
    assert record.input_after is not None
    assert record.input_after.characters < record.input_before.characters


# ── The command line ────────────────────────────────────────────────────────────


@pytest.fixture
def cli(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> tuple[Path, Path]:
    request_path = tmp_path / "request.json"
    request_path.write_text(round_one_request().model_dump_json(), encoding="utf-8")
    monkeypatch.setattr(round_one_cli, "get_model_endpoint_settings", velum_settings)
    monkeypatch.setattr(round_one_cli, "get_seia_evaluator_settings", evaluator_limits)
    return request_path, tmp_path / "runs" / "evaluation.json"


def run_cli(script: Script, *args: str) -> None:
    with round_one_agent.override(model=script.model):
        round_one_cli.main(list(args))


def read_meta(output: Path) -> dict[str, Any]:  # Any: parsed JSON, nested values of any shape
    meta: dict[str, Any] = json.loads(round_one_cli.meta_path(output).read_text(encoding="utf-8"))
    return meta


def test_the_command_line_writes_the_evaluation_and_a_run_meta_without_content(cli: tuple[Path, Path]) -> None:
    request_path, output = cli
    script = Script(costly(round_one_args(1, 2), input_tokens=1_000, output_tokens=200))

    run_cli(script, str(request_path), str(output), "--input", "dedupe")

    written = RoundOneEvaluation.model_validate_json(output.read_text(encoding="utf-8"))
    assert written == RoundOneEvaluation.model_validate(round_one_args(1, 2))
    meta = read_meta(output)
    assert (meta["provider"], meta["api"], meta["model"], meta["input_variant"]) == (
        "velum",
        "responses",
        "inkling-2-mini",
        "dedupe",
    )
    assert meta["passed"] is True
    assert isinstance(meta["git_sha"], str)
    assert meta["limits"] == evaluator_limits().model_dump()
    (attempt,) = meta["attempts"]
    assert attempt["usage"]["input_tokens"] == 1_000
    assert attempt["requests"][0]["finish_reason"] == "tool_call"
    assert attempt["observations"] == 2
    assert set(meta["dedupe_removed"]) == {"header_lines", "repeated_lines"}
    text = json.dumps(meta)
    assert round_one_request().filing[1].text not in text
    assert written.observations[0].summary not in text


def test_a_failed_run_writes_its_run_meta_and_raises(cli: tuple[Path, Path]) -> None:
    request_path, output = cli

    with pytest.raises(UnexpectedModelBehavior):
        run_cli(Script(call(ROUND_ONE_OUTPUT_TOOL, round_one_args(2))), str(request_path), str(output))

    meta = read_meta(output)
    assert meta["passed"] is False
    (attempt,) = meta["attempts"]
    assert attempt["error_type"] == "UnexpectedModelBehavior"
    assert attempt["usage"]["requests"] == 3
    assert not output.exists()


def test_a_response_without_usage_fails_the_run(cli: tuple[Path, Path]) -> None:
    request_path, output = cli

    def unmeasured(_messages: list[ModelMessage], _info: AgentInfo) -> ModelResponse:
        return ModelResponse(
            parts=[ToolCallPart(ROUND_ONE_OUTPUT_TOOL, round_one_args(1))], usage=RequestUsage(unmeasured_requests=1)
        )

    with pytest.raises(UsageLimitUnavailableWarning):
        run_cli(Script(unmeasured), str(request_path), str(output))

    assert read_meta(output)["passed"] is False


def test_the_probe_cuts_the_filing_and_passes_on_a_later_try(cli: tuple[Path, Path]) -> None:
    request_path, output = cli
    invalid = call(ROUND_ONE_OUTPUT_TOOL, round_one_args(2))
    script = Script(invalid, invalid, invalid, call(ROUND_ONE_OUTPUT_TOOL, round_one_args(1)))

    run_cli(script, str(request_path), str(output), "--probe-tokens", "3")

    meta = read_meta(output)
    assert meta["probe_tokens"] == 3
    assert meta["passed"] is True
    assert [a["outcome"] for a in meta["attempts"]] == ["error", "ok"]
    sent = str(script.turns[0][0][0])
    assert round_one_request().filing[0].text[:12] in sent
    assert round_one_request().filing[0].text[12:] not in sent
    assert round_one_request().filing[1].text not in sent


def test_the_probe_stops_after_three_failed_tries(cli: tuple[Path, Path]) -> None:
    request_path, output = cli

    with pytest.raises(UnexpectedModelBehavior):
        run_cli(
            Script(call(ROUND_ONE_OUTPUT_TOOL, round_one_args(2))),
            str(request_path),
            str(output),
            "--probe-tokens",
            "3",
        )

    meta = read_meta(output)
    assert meta["passed"] is False
    assert len(meta["attempts"]) == round_one_cli.PROBE_TRIES


def test_the_probe_does_not_retry_a_usage_limit(cli: tuple[Path, Path]) -> None:
    request_path, output = cli
    oversized = costly(round_one_args(1), input_tokens=900_001, output_tokens=10)
    script = Script(oversized, oversized, oversized)

    with pytest.raises(UsageLimitExceeded):
        run_cli(script, str(request_path), str(output), "--probe-tokens", "3")

    (attempt,) = read_meta(output)["attempts"]
    assert attempt["error_type"] == "UsageLimitExceeded"
    assert len(script.turns) == 1


def test_runs_sharing_a_folder_keep_their_own_run_meta(cli: tuple[Path, Path]) -> None:
    request_path, output = cli
    second = output.with_name("second.json")

    run_cli(Script(call(ROUND_ONE_OUTPUT_TOOL, round_one_args(1))), str(request_path), str(output))
    with pytest.raises(UnexpectedModelBehavior):
        run_cli(Script(call(ROUND_ONE_OUTPUT_TOOL, round_one_args(2))), str(request_path), str(second))

    assert read_meta(output)["passed"] is True
    assert read_meta(second)["passed"] is False


@pytest.mark.parametrize("tokens", ["0", "-5"])
def test_the_probe_needs_a_positive_token_count(cli: tuple[Path, Path], tokens: str) -> None:
    request_path, output = cli
    script = Script(call(ROUND_ONE_OUTPUT_TOOL, round_one_args(1)))

    with pytest.raises(SystemExit):
        run_cli(script, str(request_path), str(output), "--probe-tokens", tokens)
