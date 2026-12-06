"""Live smoke tests against Velum's Inkling: skipped unless ``HIF_LIVE_LLM=1``.

Run with ``HIF_LIVE_LLM=1 uv run pytest tests/platform/test_llm_live.py`` after setting
``PLATFORM_VELUM_API_KEY`` in ``.env``. CI never sets the flag, so it never calls the network.
"""

import os

import pytest
from pydantic import BaseModel

from platform_api.services.llm import velum_agent
from platform_api.settings import get_velum_settings

pytestmark = pytest.mark.skipif(os.environ.get("HIF_LIVE_LLM") != "1", reason="live model test: set HIF_LIVE_LLM=1")


class Footprint(BaseModel):
    comuna: str
    hectares: float


def test_inkling_answers_text() -> None:
    agent = velum_agent(get_velum_settings(), str, "Follow the user's instruction exactly.")
    assert "OK" in agent.run_sync("Reply with exactly: OK").output


def test_inkling_returns_structured_output() -> None:
    agent = velum_agent(get_velum_settings(), Footprint, "Extract the project's comuna and area in hectares.")
    result = agent.run_sync("El proyecto ocupa 12,5 hectáreas en la comuna de Quilicura.")
    assert result.output.comuna == "Quilicura"
    assert result.output.hectares == pytest.approx(12.5)
