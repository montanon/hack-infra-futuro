"""What an evaluator run used, without content: tokens, requests, finish reasons and time (HIF-147).

A ``RunRecord`` is filled while the run goes, so a run that fails (a usage limit, a timeout, output
that never validates) still reports what it spent. Every model call of a run (the consensus runs and
the verification pass) shares its one ``usage``, so the token cap counts them together.
"""

import time
from dataclasses import dataclass, field

from pydantic_ai import Agent, AgentRetries
from pydantic_ai.messages import ModelResponse
from pydantic_ai.models import Model
from pydantic_ai.usage import RunUsage, UsageLimits

from platform_api.services.seia_evaluator.consensus import ConsensusStats
from platform_api.services.seia_evaluator.filing_dedupe import DedupeCounts, InputSize
from platform_api.services.seia_evaluator.mandatory_checks import ChecksSummary
from platform_api.services.seia_evaluator.verification import DroppedObservation, VerificationStats


@dataclass(frozen=True)
class RequestRecord:
    """One model request: the call it belongs to, how long it took, why the model stopped, and its tokens."""

    call: str
    seconds: float
    finish_reason: str | None
    input_tokens: int
    output_tokens: int
    reasoning_tokens: int

    @classmethod
    def of(cls, call: str, response: ModelResponse, seconds: float) -> "RequestRecord":
        usage = response.usage
        return cls(
            call,
            round(seconds, 3),
            response.finish_reason,
            usage.input_tokens,
            usage.output_tokens,
            usage.output_reasoning_tokens,
        )


@dataclass
class RunRecord:
    """The run's usage (shared with Pydantic AI, so it counts as it goes), its requests, its input size,
    for the dedupe variant how many lines the dedupe removed, and the stats of each switch that ran."""

    usage: RunUsage = field(default_factory=RunUsage)
    requests: list[RequestRecord] = field(default_factory=list)
    input_before: InputSize | None = None
    input_after: InputSize | None = None
    dedupe_removed: DedupeCounts | None = None
    checks: ChecksSummary | None = None
    consensus: ConsensusStats | None = None
    verification: VerificationStats | None = None
    # The observations the verification pass removed, with why; kept out of the run metadata (content).
    dropped: list[DroppedObservation] = field(default_factory=list)


async def run_recorded[DepsT, OutputT](
    agent: Agent[DepsT, OutputT],
    prompt: str,
    record: RunRecord,
    *,
    model: Model,
    deps: DepsT,
    retries: AgentRetries,
    usage_limits: UsageLimits,
    call: str = "round_one",
) -> OutputT:
    """``agent.run``, recording each model request in ``record`` as it completes, under ``call``.

    A usage limit is raised inside the request's node, before any node follows it, so the ``finally``
    records the responses no node reported, the one that tripped the limit included. Several calls
    may share ``record`` at once: each counts only its own responses.
    """
    started = time.monotonic()
    recorded = 0
    async with agent.iter(
        prompt, model=model, deps=deps, retries=retries, usage_limits=usage_limits, usage=record.usage
    ) as run:
        try:
            async for node in run:
                if Agent.is_model_request_node(node):
                    started = time.monotonic()
                elif Agent.is_call_tools_node(node):
                    record.requests.append(RequestRecord.of(call, node.model_response, time.monotonic() - started))
                    recorded += 1
        finally:
            responses = [message for message in run.all_messages() if isinstance(message, ModelResponse)]
            for response in responses[recorded:]:
                record.requests.append(RequestRecord.of(call, response, time.monotonic() - started))
    if run.result is None:  # pragma: no cover - iter only ends at End, which sets the result
        raise RuntimeError("the agent run ended without a result")
    return run.result.output
