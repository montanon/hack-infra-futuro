"""Builders and model scripts for the SEIA evaluator tests.

Every project, filing and observation here is synthetic: shaped like a data-centre DIA (Cerrillos-like),
with made-up ids, and nothing copied from data/seia or the corpus gold files.
"""

from collections.abc import Callable, Mapping
from datetime import date
from typing import Any

import httpx2
from pydantic_ai.messages import (
    ModelMessage,
    ModelRequest,
    ModelResponse,
    ToolCallPart,
    ToolReturnPart,
)
from pydantic_ai.models import create_async_httpx2_client
from pydantic_ai.models.function import AgentInfo, FunctionModel

from platform_api.services.seia_evaluator.evaluation_contracts import (
    AdendaAnswer,
    FilingSection,
    Instrument,
    Observation,
    ObservationCategory,
    ProjectProfile,
    RoundOneRequest,
    RoundTwoRequest,
    SpecialNeed,
)
from platform_api.settings import SeiaEvaluatorSettings, VelumSettings

KEY = "rk_test_not_a_real_key"
SYNTHETIC_EXPEDIENTE_ID = "9000000001"
SYNTHETIC_FILED_ON = date(2019, 7, 17)

# Tool-call arguments are JSON-like: Any is what Pydantic AI's ToolCallPart takes.
Args = dict[str, Any]
Step = Callable[[list[ModelMessage], AgentInfo], ModelResponse]


def velum_settings() -> VelumSettings:
    return VelumSettings(api_key=KEY, _env_file=None)  # type: ignore[arg-type,call-arg]  # str coerces to SecretStr; _env_file is pydantic-settings' init kwarg


def evaluator_limits(**overrides: object) -> SeiaEvaluatorSettings:
    """The evaluator's default limits with ``overrides``. Every field is passed, so the environment, which
    pydantic-settings reads only for fields left out, cannot change them."""
    defaults = {name: field.default for name, field in SeiaEvaluatorSettings.model_fields.items()}
    return SeiaEvaluatorSettings.model_validate(defaults | overrides)


def _unreachable(request: httpx2.Request) -> httpx2.Response:
    raise AssertionError(f"the model was overridden; nothing should reach {request.url}")


def unreachable_client() -> httpx2.AsyncClient:
    return create_async_httpx2_client(transport=httpx2.MockTransport(_unreachable))


def project(**overrides: object) -> ProjectProfile:
    fields: dict[str, object] = {
        "name": "Centro de datos sintético",
        "instrument": Instrument.DIA,
        "typology": "b.1",
        "regions": ["Metropolitana"],
        "comunas": ["Cerrillos"],
        "sea_office": "SEA Región Metropolitana",
        "special_needs": [SpecialNeed.WATER_CLIMATE, SpecialNeed.FUEL_GENERATORS],
        "expediente_id": SYNTHETIC_EXPEDIENTE_ID,
        "filed_on": SYNTHETIC_FILED_ON,
    }
    return ProjectProfile.model_validate(fields | overrides)


def round_one_request() -> RoundOneRequest:
    return RoundOneRequest(
        project=project(),
        filing=[
            FilingSection(
                chapter="Capítulo 1 Descripción del proyecto", text="Dos edificios y generadores de respaldo."
            ),
            FilingSection(chapter="Capítulo 4 Antecedentes art. 11", text="Consumo de agua de enfriamiento sin cifra."),
        ],
    )


def observation_args(number: int, category: str = "dato_faltante") -> Args:
    return {
        "number": number,
        "chapter": "Descripción de proyecto",
        "category": category,
        "summary": "Se solicita al Titular indicar la potencia de los generadores de respaldo.",
        "filing_reference": "Capítulo 1 Descripción del proyecto",
        "legal_basis": "RSEIA art. 19",
    }


def round_one_args(*numbers: int, category: str = "dato_faltante") -> Args:
    return {
        "summary": "La DIA requiere precisar los generadores de respaldo.",
        "observations": [observation_args(n, category) for n in numbers],
    }


def round_two_request() -> RoundTwoRequest:
    return RoundTwoRequest(
        project=project(),
        icsara=[
            Observation(
                number=n,
                chapter="Descripción de proyecto",
                category=ObservationCategory.MISSING_INFORMATION,
                summary=f"Observación sintética {n}.",
            )
            for n in (1, 2, 3)
        ],
        adenda=[AdendaAnswer(observation_number=1, answer="Se indica la potencia.")],
    )


def follow_up_args(number: str, follow_up: str, parent_number: int | None) -> Args:
    return {
        "number": number,
        "chapter": "Descripción de proyecto",
        "category": "respuesta_insuficiente",
        "summary": "Se reitera la observación.",
        "follow_up": follow_up,
        "parent_number": parent_number,
    }


def complementary_args(*observations: Args) -> Args:
    return {"summary": "La Adenda deja observaciones pendientes.", "observations": list(observations)}


# ── Scripted models ─────────────────────────────────────────────────────────────


def call(tool_name: str, args: Mapping[str, Any]) -> Step:
    """A model turn that calls one tool (a function tool or an output tool)."""

    def step(_messages: list[ModelMessage], _info: AgentInfo) -> ModelResponse:
        return ModelResponse(parts=[ToolCallPart(tool_name, dict(args))])

    return step


class Script:
    """A FunctionModel body that plays its steps in order, repeats the last one, and records each turn."""

    def __init__(self, *steps: Step) -> None:
        self.steps = steps
        self.turns: list[tuple[list[ModelMessage], AgentInfo]] = []

    def __call__(self, messages: list[ModelMessage], info: AgentInfo) -> ModelResponse:
        self.turns.append((list(messages), info))
        return self.steps[min(len(self.turns), len(self.steps)) - 1](messages, info)

    @property
    def model(self) -> FunctionModel:
        return FunctionModel(self)

    def last_request_parts(self, turn: int) -> list[object]:
        """The parts of the request the model received at ``turn`` (0-based)."""
        messages, _info = self.turns[turn]
        request = messages[-1]
        assert isinstance(request, ModelRequest)
        return list(request.parts)

    def retry_prompts(self, turn: int) -> list[ToolReturnPart]:
        """The retry requests sent back to the model at ``turn``; Pydantic AI 2.79 marks them ``retried``."""
        return [p for p in self.last_request_parts(turn) if isinstance(p, ToolReturnPart) and p.outcome == "retried"]

    def tool_returns(self, turn: int, tool_name: str) -> list[object]:
        parts = self.last_request_parts(turn)
        return [
            p.content
            for p in parts
            if isinstance(p, ToolReturnPart) and p.tool_name == tool_name and p.outcome != "retried"
        ]
