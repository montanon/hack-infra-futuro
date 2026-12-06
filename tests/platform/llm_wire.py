"""Responses API bodies, as an OpenAI-compatible server returns them, for the model-layer tests."""

from collections.abc import Mapping, Sequence

import httpx2

# The output tool Pydantic AI declares for an agent's output_type when the agent names none.
OUTPUT_TOOL = "final_result"


def responses_body(
    output: Sequence[Mapping[str, object]], *, model: str = "inkling-2-mini", reasoning_tokens: int = 0
) -> httpx2.Response:
    return httpx2.Response(
        200,
        json={
            "id": "resp_test",
            "object": "response",
            "created_at": 0,
            "model": model,
            "status": "completed",
            "output": [dict(item) for item in output],
            "usage": {
                "input_tokens": 10,
                "output_tokens": 5 + reasoning_tokens,
                "total_tokens": 15 + reasoning_tokens,
                "input_tokens_details": {"cached_tokens": 0},
                "output_tokens_details": {"reasoning_tokens": reasoning_tokens},
            },
            "parallel_tool_calls": True,
            "tool_choice": "auto",
            "tools": [],
        },
    )


def function_call(arguments: str, *, name: str = OUTPUT_TOOL, model: str = "inkling-2-mini") -> httpx2.Response:
    """A response whose only item calls ``name`` (by default, the output tool) with ``arguments``."""
    item = {
        "type": "function_call",
        "id": "fc_1",
        "call_id": "call_1",
        "name": name,
        "arguments": arguments,
        "status": "completed",
    }
    return responses_body([item], model=model)
