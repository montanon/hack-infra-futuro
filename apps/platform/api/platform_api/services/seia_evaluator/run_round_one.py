"""Command line for round 1: read a ``RoundOneRequest`` JSON file, run the agent, write the ``RoundOneEvaluation``.

    uv run python -m platform_api.services.seia_evaluator.run_round_one REQUEST.json OUTPUT.json \\
        [--input full|dedupe] [--checks] [--consensus N] [--verify] [--probe-tokens N]

``--checks``, ``--consensus N`` and ``--verify`` are the switches of ``round_one_pipeline``; any
combination works, e.g. ``--input dedupe --checks --consensus 3 --verify``.

It calls the endpoint ``PLATFORM_LLM_PROVIDER`` selects (``velum`` or ``openai``) live, with its key
from the environment or from ``.env`` in the working directory, within ``SeiaEvaluatorSettings``.
Next to ``OUTPUT.json`` it writes ``OUTPUT.run-meta.json`` (``runs/a.json`` gets ``runs/a.run-meta.json``,
so runs sharing a folder keep their own): the commit, endpoint, switches, input variant and size, the lines
the dedupe removed, limits, the stats of the checks, consensus and verification, and per attempt the
usage, cost, each request's call, time and finish reason, and the outcome. With ``--verify`` the
dropped observations and why go to ``OUTPUT.verify-dropped.json``.
It holds no filing or output text, and it is written when the run fails too; the failure is then
raised as is, so a caller sees an auth, quota, limit or outage error as such.

``--probe-tokens N`` is the endpoint probe (ADR-0035): the filing is cut to about N tokens and the
run is tried up to ``PROBE_TRIES`` times, stopping at the first that returns valid output. Only
invalid output (``UnexpectedModelBehavior``) is tried again; a usage limit, a timeout or an HTTP
error ends the probe at once (ADR-0035). The run metadata then says ``passed``. A probe is a pass/fail check, not a scored run.
"""

import argparse
import asyncio
import hashlib
import json
import subprocess
import time
import warnings
from collections.abc import Sequence
from dataclasses import asdict
from datetime import UTC, datetime
from pathlib import Path

from pydantic_ai.exceptions import ModelHTTPError, UnexpectedModelBehavior, UsageLimitUnavailableWarning

from platform_api.services.llm import model_http_client
from platform_api.services.seia_evaluator.evaluation_contracts import RoundOneEvaluation, RoundOneRequest
from platform_api.services.seia_evaluator.filing_dedupe import CHARACTERS_PER_TOKEN, InputVariant
from platform_api.services.seia_evaluator.round_one_pipeline import RoundOneOptions
from platform_api.services.seia_evaluator.run_record import RunRecord
from platform_api.services.seia_evaluator.seia_evaluator_agent import evaluate_round_one
from platform_api.settings import (
    ModelEndpointSettings,
    SeiaEvaluatorSettings,
    get_model_endpoint_settings,
    get_seia_evaluator_settings,
)

META_SUFFIX = ".run-meta.json"
DROPPED_SUFFIX = ".verify-dropped.json"
PROBE_TRIES = 3


def meta_path(output: Path) -> Path:
    """Where the run metadata of ``output`` goes: beside it, named after it."""
    return output.with_name(output.stem + META_SUFFIX)


def dropped_path(output: Path) -> Path:
    """Where the observations the verification dropped go: beside ``output``, named after it."""
    return output.with_name(output.stem + DROPPED_SUFFIX)


def positive_int(value: str) -> int:
    number = int(value)
    if number <= 0:
        raise argparse.ArgumentTypeError(f"must be a positive number, got {value}")
    return number


def truncated(request: RoundOneRequest, tokens: int) -> RoundOneRequest:
    """The request with its filing cut, in order, to about ``tokens`` tokens of text."""
    budget = tokens * CHARACTERS_PER_TOKEN
    sections = []
    for section in request.filing:
        if budget <= 0:
            break
        sections.append(section.model_copy(update={"text": section.text[:budget]}))
        budget -= len(section.text)
    return request.model_copy(update={"filing": sections})


def _git(*args: str) -> str | None:
    try:
        done = subprocess.run(  # noqa: S603 - fixed argv, no user input: the CLI records its commit
            ["git", *args],  # noqa: S607 - git from PATH, as every developer command here
            cwd=Path(__file__).parent,
            capture_output=True,
            text=True,
            check=True,
        )
    except (OSError, subprocess.CalledProcessError):
        return None
    return done.stdout.strip()


def attempt_meta(
    record: RunRecord, seconds: float, evaluation: RoundOneEvaluation | None, error: BaseException | None
) -> dict[str, object]:
    """One attempt, without content: outcome, error type (and HTTP status), usage, cost and requests."""
    usage = record.usage
    return {
        "outcome": "ok" if error is None else "error",
        "error_type": None if error is None else type(error).__name__,
        "http_status": error.status_code if isinstance(error, ModelHTTPError) else None,
        "seconds": round(seconds, 3),
        "usage": {
            "requests": usage.requests,
            "input_tokens": usage.input_tokens,
            "cache_read_tokens": usage.cache_read_tokens,
            "output_tokens": usage.output_tokens,
            "reasoning_tokens": usage.output_reasoning_tokens,
            "total_tokens": usage.total_tokens,
            "unmeasured_requests": usage.unmeasured_requests,
        },
        # Pydantic AI's price table; check it against the model page before quoting a cost.
        "cost_usd": None if usage.cost is None else float(usage.cost),
        "requests": [vars(request) for request in record.requests],
        "observations": None if evaluation is None else len(evaluation.observations),
    }


async def _evaluate(
    request: RoundOneRequest,
    settings: ModelEndpointSettings,
    limits: SeiaEvaluatorSettings,
    variant: InputVariant,
    record: RunRecord,
    *,
    options: RoundOneOptions,
) -> RoundOneEvaluation:
    async with model_http_client() as client:
        return await evaluate_round_one(
            request, settings, client, limits=limits, input_variant=variant, options=options, record=record
        )


def main(argv: Sequence[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Run round 1 of the SEIA evaluator on a request file.")
    parser.add_argument("request", type=Path, help="RoundOneRequest as JSON")
    parser.add_argument("output", type=Path, help="where to write the RoundOneEvaluation as JSON")
    parser.add_argument("--input", type=InputVariant, choices=list(InputVariant), default=InputVariant.FULL)
    parser.add_argument("--checks", action="store_true", help="give the model the mandatory-content checks")
    parser.add_argument("--consensus", type=positive_int, default=1, help="merge N concurrent runs (default 1)")
    parser.add_argument("--verify", action="store_true", help="drop observations the filing does not support")
    parser.add_argument(
        "--probe-tokens", type=positive_int, help="probe: cut the filing to about N tokens, up to 3 tries"
    )
    args = parser.parse_args(argv)
    options = RoundOneOptions(checks=args.checks, consensus=args.consensus, verify=args.verify)
    raw = args.request.read_bytes()
    request = RoundOneRequest.model_validate_json(raw)
    if args.probe_tokens:
        request = truncated(request, args.probe_tokens)
    settings = get_model_endpoint_settings()
    limits = get_seia_evaluator_settings()
    meta: dict[str, object] = {
        "started_utc": datetime.now(UTC).isoformat(timespec="seconds"),
        "git_sha": _git("rev-parse", "HEAD"),
        "git_dirty": None if (status := _git("status", "--porcelain")) is None else bool(status),
        "request_file": str(args.request),
        "request_sha256": hashlib.sha256(raw).hexdigest(),
        "provider": settings.provider,
        "api": "responses",
        "model": settings.model,
        "base_url": settings.base_url,
        "reasoning_effort": settings.reasoning_effort,
        "output_retries": settings.output_retries,
        "limits": limits.model_dump(),
        "input_variant": str(args.input),
        "switches": {"input": str(args.input)} | asdict(options),
        "probe_tokens": args.probe_tokens,
    }
    attempts: list[dict[str, object]] = []
    error: Exception | None = None
    record = RunRecord()
    for _ in range(PROBE_TRIES if args.probe_tokens else 1):
        record = RunRecord()
        started = time.monotonic()
        try:
            with warnings.catch_warnings():
                # A response without usage would leave the token cap unenforced: fail instead (ADR-0035).
                warnings.simplefilter("error", UsageLimitUnavailableWarning)
                evaluation = asyncio.run(_evaluate(request, settings, limits, args.input, record, options=options))
        except Exception as exc:  # noqa: BLE001 - recorded in the run metadata, raised once no try is left
            error = exc
            attempts.append(attempt_meta(record, time.monotonic() - started, None, exc))
            if isinstance(exc, UnexpectedModelBehavior):
                continue
            break
        error = None
        attempts.append(attempt_meta(record, time.monotonic() - started, evaluation, None))
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(evaluation.model_dump_json(indent=2) + "\n", encoding="utf-8")
        break
    meta |= {
        "finished_utc": datetime.now(UTC).isoformat(timespec="seconds"),
        "input_before": None if record.input_before is None else vars(record.input_before),
        "input_after": None if record.input_after is None else vars(record.input_after),
        "dedupe_removed": None if record.dedupe_removed is None else vars(record.dedupe_removed),
        "checks": None if record.checks is None else asdict(record.checks),
        "consensus": None if record.consensus is None else asdict(record.consensus),
        "verification": None if record.verification is None else asdict(record.verification),
        "passed": error is None,
        "attempts": attempts,
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    meta_path(args.output).write_text(json.dumps(meta, indent=2) + "\n", encoding="utf-8")
    if options.verify and error is None:
        dropped = [
            {"stage": d.stage, "reason": d.reason, "observation": d.observation.model_dump()} for d in record.dropped
        ]
        dropped_path(args.output).write_text(json.dumps(dropped, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    if error is not None:
        raise error


if __name__ == "__main__":
    main()
