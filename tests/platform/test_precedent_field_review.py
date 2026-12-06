"""Live review of one DIA field against the precedent's first ICSARA (HIF-246), with the model mocked.

The route runs the real agent over a mocked Responses transport (as ``test_llm_api.py`` does), so the
prompt, output parsing and error mapping are the real ones; nothing reaches the network.
"""

import asyncio
import json
from collections.abc import Callable, Coroutine, Iterator, Mapping, Sequence
from pathlib import Path

import httpx2
import pytest
from fastapi.testclient import TestClient
from pydantic_ai.models import create_async_httpx2_client
from sqlalchemy.orm import Session

from hif_db.service import read_session
from hif_similares.themes import Theme
from platform_api.api.auth import get_authenticator
from platform_api.api.llm import get_velum_client
from platform_api.main import create_app
from platform_api.services import precedent_field_review
from platform_api.services.auth import Caller, DevAuthenticator, DisabledPublicConfig, MissingTokenError
from platform_api.services.precedent_field_review import MAX_FINDINGS, precedent_rows, rows_for
from platform_api.settings import get_velum_settings
from tests.platform.llm_wire import function_call
from tests.platform.roles import RoleAuthenticator
from tests.platform.test_llm import KEY, Handler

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


class _RequiresToken:
    """Signs nobody in without a bearer token, as Cognito mode does."""

    def authenticate(self, token: str | None) -> Caller:
        del token
        raise MissingTokenError("sign in first")

    def public_config(self) -> DisabledPublicConfig:
        return DisabledPublicConfig()


def post(
    handler: Handler | Callable[[httpx2.Request], Coroutine[None, None, httpx2.Response]],
    body: dict[str, object],
    authenticator: object | None = None,
    *,
    session: Session | None = None,
) -> httpx2.Response:
    app = create_app(worker=False)
    app.dependency_overrides[get_velum_client] = lambda: create_async_httpx2_client(
        transport=httpx2.MockTransport(handler)
    )
    app.dependency_overrides[get_authenticator] = lambda: authenticator or DevAuthenticator(email="dev@localhost")
    app.dependency_overrides[read_session] = lambda: session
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
    assert response.json() == {"findings": [], "model": None, "reason": "sin_precedentes"}


@pytest.mark.parametrize(
    "body",
    [
        {"theme": "capitulo_inventado", "text": TEXT},
        {"theme": "normativa", "text": ""},
        {"theme": "normativa", "text": "   "},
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


def answering(findings: Sequence[Mapping[str, object]]) -> Handler:
    return lambda _request: function_call(json.dumps({"findings": findings}))


def test_a_reviewed_text_has_no_reason() -> None:
    first = rows_for(Theme.NORMATIVA)[0].id
    finding = {"problem_id": first, "status": "no_encontrado", "where": None, "advice": ADVICE}

    response = post(answering([finding]), {"theme": "normativa", "text": TEXT})

    assert response.status_code == 200
    assert response.json()["reason"] is None


@pytest.mark.parametrize(
    "findings",
    [
        [],
        [{"problem_id": "R1-INVENTADO", "status": "cubierto", "where": None, "advice": ADVICE}],
    ],
    ids=["empty", "invented-ids"],
)
def test_rows_but_nothing_usable_is_502_not_an_empty_review(findings: list[dict[str, object]]) -> None:
    response = post(answering(findings), {"theme": "normativa", "text": TEXT})

    assert response.status_code == 502
    assert response.json()["detail"] == "El agente no devolvió observaciones utilizables"


@pytest.mark.parametrize(
    "advice",
    [
        "¿El texto indica la zona del plan regulador?",
        "Indica la zona del plan regulador?",
        "El texto no adjunta el pronunciamiento. Acredita lo pedido en el Ord. N° 207/2022.",
        "El texto no aborda la zona. Indica lo que resolvió la Res. 207/2022.",
        "El texto no aborda la zona, como pasó en Colina. Indica la zona.",
        "El texto no aborda la zona, como en Data Center SCL02-SCL03. Indica la zona.",
        "El texto no aborda la zona. " + "Indica la zona del plan regulador comunal vigente. " * 6,
    ],
    ids=["question", "trailing-question", "oficio", "resolution", "comuna", "project", "too-long"],
)
def test_advice_that_breaks_the_rules_is_dropped(advice: str) -> None:
    rows = rows_for(Theme.NORMATIVA)
    good = {"problem_id": rows[0].id, "status": "parcial", "where": None, "advice": ADVICE}
    bad = {"problem_id": rows[1].id, "status": "no_encontrado", "where": None, "advice": advice}

    kept = post(answering([bad, good]), {"theme": "normativa", "text": TEXT})
    alone = post(answering([bad]), {"theme": "normativa", "text": TEXT})

    assert kept.status_code == 200
    assert [f["precedent"]["problem_id"] for f in kept.json()["findings"]] == [rows[0].id]
    assert alone.status_code == 502


def test_a_model_slower_than_the_deadline_is_503(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(precedent_field_review, "TIMEOUT_SECONDS", 0.05)

    async def slow(_request: httpx2.Request) -> httpx2.Response:
        await asyncio.sleep(5)
        raise AssertionError("the deadline should have cancelled this call")

    response = post(slow, {"theme": "normativa", "text": TEXT})

    assert response.status_code == 503


def test_a_rejected_request_is_502() -> None:
    def rejected(_request: httpx2.Request) -> httpx2.Response:
        return httpx2.Response(400, json={"error": {"message": "bad request"}})

    response = post(rejected, {"theme": "normativa", "text": TEXT})

    assert response.status_code == 502
    assert KEY not in response.text


def test_form_templates_and_rows_naming_a_person_never_reach_the_model(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    problems = [
        {"id": "R1-OK", "round": 1, "theme": "normativa", "summary": "Acredite el cumplimiento del D.S. 38."},
        {"id": "R1-FORM", "round": 1, "theme": "normativa", "summary": "Norma [nombre de la norma aplicable]."},
        {"id": "R1-PERSONA", "round": 1, "theme": "normativa", "summary": "Según indicó la Sra. Pérez, aclare."},
        {"id": "R2-OK", "round": 2, "theme": "normativa", "summary": "Segunda ronda, aclare."},
    ]
    (tmp_path / "problems").mkdir()
    (tmp_path / "problems" / "2155167505.json").write_text(json.dumps({"problems": problems}), encoding="utf-8")
    monkeypatch.setattr(precedent_field_review, "DATA_DIR", tmp_path)
    precedent_rows.cache_clear()
    prompts: list[str] = []

    def model(request: httpx2.Request) -> httpx2.Response:
        prompts.append(request.content.decode())
        return function_call(
            json.dumps({"findings": [{"problem_id": "R1-OK", "status": "parcial", "where": None, "advice": ADVICE}]})
        )

    try:
        response = post(model, {"theme": "normativa", "text": TEXT})
    finally:
        precedent_rows.cache_clear()

    assert response.status_code == 200
    assert "R1-OK" in prompts[0]
    for excluded in ("R1-FORM", "nombre de la norma", "R1-PERSONA", "Pérez", "R2-OK"):
        assert excluded not in prompts[0]


def test_no_token_is_401_and_never_reaches_the_model() -> None:
    response = post(never_called, {"theme": "normativa", "text": TEXT}, authenticator=_RequiresToken())

    assert response.status_code == 401


@pytest.mark.parametrize("group", ["vecino", "evaluador", "sin-rol"])
def test_non_titular_role_is_403_and_never_reaches_the_model(group: str) -> None:
    response = post(never_called, {"theme": "normativa", "text": TEXT}, authenticator=RoleAuthenticator(group))

    assert response.status_code == 403


def test_signed_in_titular_can_review_a_field() -> None:
    first = rows_for(Theme.NORMATIVA)[0].id
    finding = {"problem_id": first, "status": "parcial", "where": None, "advice": ADVICE}

    response = post(
        answering([finding]), {"theme": "normativa", "text": TEXT}, authenticator=RoleAuthenticator("titular")
    )

    assert response.status_code == 200


def test_oversized_text_as_titular_is_422_and_never_reaches_the_model() -> None:
    response = post(
        never_called, {"theme": "normativa", "text": "x" * 8001}, authenticator=RoleAuthenticator("titular")
    )

    assert response.status_code == 422
