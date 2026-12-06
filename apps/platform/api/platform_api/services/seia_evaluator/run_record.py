"""What an evaluator run used, without content: tokens, requests, finish reasons and time (HIF-147).

A ``RunRecord`` is filled while the run goes, so a run that fails (a usage limit, a timeout, output
that never validates) still reports what it spent.
"""

import time
from dataclasses import dataclass, field

from pydantic_ai import Agent, AgentRetries
from pydantic_ai.messages import ModelResponse
from pydantic_ai.models import Model
from pydantic_ai.usage import RunUsage, UsageLimits

from platform_api.services.seia_evaluator.filing_dedupe import InputSize


@dataclass(frozen=True)
class RequestRecord:
    """One model request: how long it took, why the model stopped, and its tokens."""

    seconds: float
    finish_reason: str | None
    input_tokens: int
    output_tokens: int
    reasoning_tokens: int

    @classmethod
    def of(cls, response: ModelResponse, seconds: float) -> "RequestRecord":
        usage = response.usage
        return cls(
            round(seconds, 3),
            response.finish_reason,
            usage.input_tokens,
            usage.output_tokens,
            usage.output_reasoning_tokens,
        )


@dataclass
class RunRecord:
    """The run's usage (shared with Pydantic AI, so it counts as it goes), its requests and its input size."""

    usage: RunUsage = field(default_factory=RunUsage)
    requests: list[RequestRecord] = field(default_factory=list)
    input_before: InputSize | None = None
    input_after: InputSize | None = None


async def run_recorded[DepsT, OutputT](
    agent: Agent[DepsT, OutputT],
    prompt: str,
    record: RunRecord,
    *,
    model: Model,
    deps: DepsT,
    retries: AgentRetries,
    usage_limits: UsageLimits,
) -> OutputT:
    """``agent.run``, recording each model request in ``record`` as it completes."""
    started = time.monotonic()
    async with agent.iter(
        prompt, model=model, deps=deps, retries=retries, usage_limits=usage_limits, usage=record.usage
    ) as run:
        async for node in run:
            if Agent.is_model_request_node(node):
                started = time.monotonic()
            elif Agent.is_call_tools_node(node):
                record.requests.append(RequestRecord.of(node.model_response, time.monotonic() - started))
    if run.result is None:  # pragma: no cover - iter only ends at End, which sets the result
        raise RuntimeError("the agent run ended without a result")
    return run.result.output
