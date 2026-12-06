"""Live smoke tests against Velum's Inkling: skipped unless ``HIF_LIVE_LLM=1``.

Run with ``HIF_LIVE_LLM=1 uv run pytest tests/platform/test_llm_live.py`` after setting
``PLATFORM_VELUM_API_KEY`` in ``.env``. CI never sets the flag, so it never calls the network.
"""

import os

import pytest
from pydantic import BaseModel

from platform_api.services.llm import velum_agent, velum_http_client
from platform_api.settings import get_velum_settings

pytestmark = [
    pytest.mark.skipif(os.environ.get("HIF_LIVE_LLM") != "1", reason="live model test: set HIF_LIVE_LLM=1"),
    pytest.mark.anyio,
]


@pytest.fixture
def anyio_backend() -> str:
    return "asyncio"


class Footprint(BaseModel):
    comuna: str
    hectares: float


async def test_inkling_answers_text() -> None:
    settings = get_velum_settings()
    async with velum_http_client(settings) as client:
        agent = velum_agent(settings, client, str, "Follow the user's instruction exactly.")
        result = await agent.run("Reply with exactly: OK")
    assert "OK" in result.output


async def test_inkling_returns_structured_output() -> None:
    settings = get_velum_settings()
    async with velum_http_client(settings) as client:
        agent = velum_agent(settings, client, Footprint, "Extract the project's comuna and area in hectares.")
        result = await agent.run("El proyecto ocupa 12,5 hectáreas en la comuna de Quilicura.")
    assert result.output.comuna == "Quilicura"
    assert result.output.hectares == pytest.approx(12.5)
