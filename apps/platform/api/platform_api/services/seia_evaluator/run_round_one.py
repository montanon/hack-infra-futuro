"""Command line for round 1: read a ``RoundOneRequest`` JSON file, run the agent, write the ``RoundOneEvaluation``.

    uv run python -m platform_api.services.seia_evaluator.run_round_one REQUEST.json OUTPUT.json

It calls Velum live: the key is ``PLATFORM_VELUM_API_KEY``, read by ``get_velum_settings`` from the
environment or from ``.env`` in the working directory. Velum failures propagate as the entry point
raises them, so a caller sees an auth, quota or outage error as such.
"""

import argparse
import asyncio
from collections.abc import Sequence
from pathlib import Path

from platform_api.services.llm import velum_http_client
from platform_api.services.seia_evaluator.evaluation_contracts import RoundOneEvaluation, RoundOneRequest
from platform_api.services.seia_evaluator.seia_evaluator_agent import evaluate_round_one
from platform_api.settings import get_velum_settings


async def _evaluate(request: RoundOneRequest) -> RoundOneEvaluation:
    settings = get_velum_settings()
    async with velum_http_client() as client:
        return await evaluate_round_one(request, settings, client)


def main(argv: Sequence[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Run round 1 of the SEIA evaluator on a request file.")
    parser.add_argument("request", type=Path, help="RoundOneRequest as JSON")
    parser.add_argument("output", type=Path, help="where to write the RoundOneEvaluation as JSON")
    args = parser.parse_args(argv)
    request = RoundOneRequest.model_validate_json(args.request.read_text(encoding="utf-8"))
    evaluation = asyncio.run(_evaluate(request))
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(evaluation.model_dump_json(indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
