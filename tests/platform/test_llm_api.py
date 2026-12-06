"""The API's wiring of the model layer: one client per app lifetime, and model failures as HTTP statuses.

A route on a real app runs a real agent; only the Velum client is swapped for a mocked transport.
"""

import json
from collections.abc import Iterator
from pathlib import Path

import httpx2
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from platform_api.api.llm import VelumClientDep, VelumSettingsDep, get_velum_client
from platform_api.main import create_app
from platform_api.services.llm import velum_agent
from platform_api.settings import get_velum_settings
from tests.platform.test_llm import KEY, Footprint, Handler, client_for, completion

PATH = "/api/test-footprint"


def footprint_app() -> FastAPI:
    app = create_app()

    async def footprint(settings: VelumSettingsDep, client: VelumClientDep) -> Footprint:
        agent = velum_agent(settings, client, Footprint, "Extract the project's footprint.")
        return (await agent.run("Quilicura, 12.5 ha")).output

    app.add_api_route(PATH, footprint, methods=["POST"], operation_id="test_footprint")
    return app


@pytest.fixture(autouse=True)
def _isolated_settings(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> Iterator[None]:
    monkeypatch.chdir(tmp_path)  # no .env here
    monkeypatch.setenv("PLATFORM_VELUM_MAX_RETRIES", "0")
    get_velum_settings.cache_clear()
    yield
    get_velum_settings.cache_clear()


def call(handler: Handler) -> httpx2.Response:
    app = footprint_app()
    app.dependency_overrides[get_velum_client] = lambda: client_for(handler)
    with TestClient(app) as http:
        return http.post(PATH)


def tool_call_answer(request: httpx2.Request) -> httpx2.Response:
    (tool,) = json.loads(request.content)["tools"]
    function = {"name": tool["function"]["name"], "arguments": '{"comuna": "Quilicura", "hectares": 12.5}'}
    return completion(
        {"content": None, "tool_calls": [{"id": "c1", "type": "function", "function": function}]}, "tool_calls"
    )


def test_the_app_opens_one_client_for_its_lifetime_and_closes_it(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("PLATFORM_VELUM_API_KEY", raising=False)  # starting needs no key
    app = create_app()
    with TestClient(app):
        client = app.state.velum_client
        assert isinstance(client, httpx2.AsyncClient)
        assert not client.is_closed
    assert client.is_closed


def test_a_route_runs_an_agent_and_returns_typed_output(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("PLATFORM_VELUM_API_KEY", KEY)
    response = call(tool_call_answer)
    assert response.status_code == 200
    assert response.json() == {"comuna": "Quilicura", "hectares": 12.5}


def test_a_missing_key_is_503_naming_the_variable(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("PLATFORM_VELUM_API_KEY", raising=False)
    response = call(tool_call_answer)
    assert response.status_code == 503
    assert "PLATFORM_VELUM_API_KEY" in response.json()["detail"]


@pytest.mark.parametrize(("upstream", "expected"), [(503, 503), (429, 503), (500, 503), (401, 502), (400, 502)])
def test_model_failures_map_to_gateway_statuses(monkeypatch: pytest.MonkeyPatch, upstream: int, expected: int) -> None:
    monkeypatch.setenv("PLATFORM_VELUM_API_KEY", KEY)
    response = call(lambda _request: httpx2.Response(upstream, json={"error": {"message": "no"}}))
    assert response.status_code == expected
    assert KEY not in response.text
