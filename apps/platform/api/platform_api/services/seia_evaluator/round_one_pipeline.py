"""The round-1 switches and the order they run in: checks, then N calls and consensus, then verification (HIF-147).

Each switch is off by default, so a plain run is one call, as before:

- ``checks``: the deterministic mandatory-content checks (``mandatory_checks``) go into the prompt as evidence.
- ``consensus``: N independent calls run concurrently and ``consensus`` merges them (1 means one call, no merge).
- ``verify``: ``verification`` drops the observations whose reference or claim the filing does not support.

Every call shares the run's one usage, so the token cap counts them all together.
"""

import asyncio
from collections.abc import Awaitable, Callable
from dataclasses import dataclass

from pydantic_ai import UnexpectedModelBehavior

from platform_api.services.seia_evaluator.consensus import merge_by_consensus
from platform_api.services.seia_evaluator.evaluation_contracts import RoundOneEvaluation, RoundOneRequest
from platform_api.services.seia_evaluator.mandatory_checks import (
    render_check_evidence,
    run_mandatory_checks,
    summarize_checks,
)
from platform_api.services.seia_evaluator.run_record import RunRecord
from platform_api.services.seia_evaluator.verification import VerifyCall, verify_evaluation

# One round-1 call, given the name its requests are recorded under.
EvaluateCall = Callable[[str], Awaitable[RoundOneEvaluation]]


@dataclass(frozen=True)
class RoundOneOptions:
    checks: bool = False
    consensus: int = 1
    verify: bool = False

    def __post_init__(self) -> None:
        if self.consensus < 1:
            raise ValueError(f"consensus needs at least one run, got {self.consensus}")

    @property
    def calls(self) -> int:
        """How many model calls the run makes, each with its own output retries."""
        return self.consensus + (1 if self.verify else 0)


def check_evidence(request: RoundOneRequest, options: RoundOneOptions, record: RunRecord) -> str:
    """The checks' evidence block for the prompt, recording their summary; empty when ``checks`` is off."""
    if not options.checks:
        return ""
    results = run_mandatory_checks(request)
    record.checks = summarize_checks(request, results)
    return render_check_evidence(results)


async def run_round_one_calls(
    request: RoundOneRequest,
    options: RoundOneOptions,
    record: RunRecord,
    evaluate: EvaluateCall,
    verify: VerifyCall,
) -> RoundOneEvaluation:
    """The evaluation after the consensus and verification the options ask for.

    With consensus, a run that ends with invalid output (``UnexpectedModelBehavior``) is left out
    and counted in the stats; any other error (a usage limit, a timeout, an HTTP error), or every
    run failing, ends the whole run with that error.
    """
    if options.consensus == 1:
        evaluation = await evaluate("round_one")
    else:
        results = await asyncio.gather(
            *(evaluate(f"round_one[{i}]") for i in range(options.consensus)), return_exceptions=True
        )
        errors = [r for r in results if isinstance(r, BaseException)]
        fatal = [e for e in errors if not isinstance(e, UnexpectedModelBehavior)]
        evaluations = [r for r in results if isinstance(r, RoundOneEvaluation)]
        if fatal or not evaluations:
            raise (fatal or errors)[0]
        evaluation, record.consensus = merge_by_consensus(evaluations, runs_requested=options.consensus)
    if options.verify:
        evaluation, record.verification, record.dropped = await verify_evaluation(evaluation, request, verify)
    return evaluation
