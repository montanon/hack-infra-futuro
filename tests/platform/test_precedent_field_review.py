"""Live review of one DIA field against the precedent's first ICSARA (HIF-246), with the model mocked.

The route runs the real agent over a mocked Responses transport (as ``test_llm_api.py`` does), so the
prompt, output parsing and error mapping are the real ones; nothing reaches the network.
"""

import json
from collections.abc import Iterator
from pathlib import Path

import httpx2
import pytest
from fastapi.testclient import TestClient

from hif_similares.themes import Theme
from platform_api.api.auth import get_authenticator
from platform_api.api.llm import get_velum_client
from platform_api.main import create_app
from platform_api.services.auth import DevAuthenticator
from platform_api.services.precedent_field_review import MAX_FINDINGS, precedent_rows, rows_for
from platform_api.settings import get_velum_settings
from tests.platform.llm_wire import function_call
from tests.platform.test_llm import KEY, Handler, client_for

PATH = "/api/precedentes/revision-campo"
ADVICE = "El texto aborda la zona, pero no adjunta el CIP. Complementa con el CIP vigente."
TEXT = "El proyecto se emplaza en zona industrial según el Certificado de Informaciones Previas adjunto."


@pytest.fixture(autouse=True)
def _isolated_settings(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> Iterator[None]:
    monkeypatch.chdir(tmp_path)  # no .env here
    monkeypatch.setenv("PLATFORM_LLM_PROVIDER", "velum")
    monkeypatch.setenv("PLATFORM_VELUM_API_KEY", KEY)
    monkeypatch.setenv("PLATFORM_VELUM_MAX_RETRIES", "0")
    get_velum_settings.cache_clear()
    yield
    get_velum_settings.cache_clear()


def post(handler: Handler, body: dict[str, object]) -> httpx2.Response:
    app = create_app(worker=False)
    app.dependency_overrides[get_velum_client] = lambda: client_for(handler)
    app.dependency_overrides[get_authenticator] = lambda: DevAuthenticator(email="dev@localhost")
    with TestClient(app) as http:
        return http.post(PATH, json=body)


def never_called(request: httpx2.Request) -> httpx2.Response:
    raise AssertionError(f"no model call expected, got {request.url}")


def test_precedent_rows_drop_form_templates_and_keep_round_one() -> None:
    ids = {row.id for row in precedent_rows()}
    assert "R1-C6-6.1" not in ids  # "TITULAR Y REPRESENTANTE LEGAL": the Ficha resumen form
    assert ids
    assert all(row_id.startswith("R1-") for row_id in ids)


def test_happy_path_returns_findings_shaped_like_the_frontend() -> None:
    rows = rows_for(Theme.COMPATIBILIDAD_TERRITORIAL)
    first = rows[0].id
    answer = {
        "findings": [
            {"problem_id": first, "status": "parcial", "where": "zona industrial", "advice": ADVICE},
            {"problem_id": "R1-INVENTADO", "status": "cubierto", "where": None, "advice": "x"},
            {"problem_id": first, "status": "cubierto", "where": None, "advice": "repetido"},
        ]
    }
    prompts: list[str] = []

    def model(request: httpx2.Request) -> httpx2.Response:
        prompts.append(request.content.decode())
        return function_call(json.dumps(answer))

    response = post(model, {"theme": "compatibilidad_territorial", "text": TEXT})

    assert response.status_code == 200
    body = response.json()
    assert body["model"] == "inkling-2-mini"
    assert body["findings"] == [
        {
            "id": f"live-{first}",
            "theme": "compatibilidad_territorial",
            "status": "parcial",
            "advice": ADVICE,
            "where": "zona industrial",
            "precedent": {
                "expediente": "2155167505",
                "project": "Data Center SCL02-SCL03",
                "problem_id": first,
                "quote": rows[0].summary,
            },
            "weight": len(rows),
        }
    ]
    assert first in prompts[0]
    assert "Certificado de Informaciones Previas" in prompts[0]
    # The instructions ask for an observation in the house style, never a question.
    assert "nunca una pregunta" in prompts[0]
    assert "Complementa con" in prompts[0]
    assert "?" not in body["findings"][0]["advice"]


def test_an_invented_location_is_dropped_and_findings_are_capped() -> None:
    rows = rows_for(Theme.DESCRIPCION_PROYECTO)
    answer = {
        "findings": [
            {
                "problem_id": r.id,
                "status": "cubierto",
                "where": "texto que no está",
                "advice": "El texto no aborda esto. Indica lo concreto.",
            }
            for r in rows[:10]
        ]
    }
    response = post(lambda _r: function_call(json.dumps(answer)), {"theme": "descripcion_proyecto", "text": TEXT})

    findings = response.json()["findings"]
    assert len(findings) == MAX_FINDINGS
    assert all(f["where"] is None for f in findings)


def test_a_theme_with_no_precedent_rows_is_empty_without_a_model_call(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("PLATFORM_VELUM_API_KEY")  # not even a key is needed
    assert rows_for(Theme.ART11) == []

    response = post(never_called, {"theme": "art11", "text": TEXT})

    assert response.status_code == 200
    assert response.json() == {"findings": [], "model": None}


@pytest.mark.parametrize(
    "body",
    [
        {"theme": "capitulo_inventado", "text": TEXT},
        {"theme": "normativa", "text": ""},
        {"theme": "normativa", "text": "x" * 8001},
    ],
)
def test_bad_input_is_422(body: dict[str, object]) -> None:
    assert post(never_called, body).status_code == 422


def test_a_model_that_stays_down_is_503() -> None:
    def down(_request: httpx2.Request) -> httpx2.Response:
        return httpx2.Response(503, json={"error": {"message": "overloaded"}})

    response = post(down, {"theme": "normativa", "text": TEXT})

    assert response.status_code == 503
    assert KEY not in response.text


def test_a_missing_key_is_503(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("PLATFORM_VELUM_API_KEY")
    assert post(never_called, {"theme": "normativa", "text": TEXT}).status_code == 503
