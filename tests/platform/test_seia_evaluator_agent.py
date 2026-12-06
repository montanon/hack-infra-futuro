"""The SEIA evaluator agent loop, driven by scripted FunctionModels: no network, no real model."""

from datetime import date
from pathlib import Path

import pydantic_ai.models
import pytest
from pydantic_ai import UnexpectedModelBehavior, UsageLimitExceeded
from pydantic_ai.messages import UserPromptPart

from platform_api.services import seia_evaluator
from platform_api.services.seia_evaluator.agent_definition import (
    AGENT_DEFINITION,
    DEFINITION_PATH,
    load_agent_definition,
)
from platform_api.services.seia_evaluator.context_packs import ContextPack, ContextPackMetadata, PackKind
from platform_api.services.seia_evaluator.evaluation_contracts import (
    ComplementaryIcsaraProposal,
    RecommendedDecision,
    RoundOneEvaluation,
    SeiaPhase,
    VerdictProposal,
)
from platform_api.services.seia_evaluator.seia_evaluator_agent import (
    COMPLEMENTARY_ICSARA_OUTPUT_TOOL,
    ROUND_ONE_CLOSING_REMINDER,
    ROUND_ONE_OUTPUT_TOOL,
    VERDICT_OUTPUT_TOOL,
    evaluate_round_one,
    evaluate_round_two,
    round_one_agent,
    round_two_agent,
)
from platform_api.services.seia_evaluator.seia_evaluator_tools import SimilarProjectsAnswer
from platform_api.services.seia_evaluator.similar_projects import (
    SimilarProject,
    SimilarProjectsFinder,
    SimilarProjectsQuery,
    SimilarProjectsUnavailableError,
    placeholder_similar_projects,
)
from tests.platform.seia_evaluator_support import (
    SYNTHETIC_EXPEDIENTE_ID,
    SYNTHETIC_FILED_ON,
    Args,
    Script,
    Step,
    call,
    complementary_args,
    evaluator_limits,
    follow_up_args,
    round_one_args,
    round_one_request,
    round_two_request,
    unreachable_client,
    velum_settings,
)

pytestmark = pytest.mark.anyio

TOOL = "find_similar_projects"


@pytest.fixture
def anyio_backend() -> str:
    return "asyncio"


@pytest.fixture(autouse=True)
def block_model_requests(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(pydantic_ai.models, "ALLOW_MODEL_REQUESTS", False)


async def run_round_one(script: Script, *, context_packs: tuple[ContextPack, ...] = ()) -> RoundOneEvaluation:
    with round_one_agent.override(model=script.model):
        return await evaluate_round_one(
            round_one_request(),
            velum_settings(),
            unreachable_client(),
            limits=evaluator_limits(),
            context_packs=context_packs,
        )


def tool_answer(script: Script, turn: int) -> SimilarProjectsAnswer:
    (content,) = script.tool_returns(turn, TOOL)
    return SimilarProjectsAnswer.model_validate(content)


# ── The definition is the system prompt ─────────────────────────────────────────


def test_the_definition_is_loaded_from_the_agent_folder() -> None:
    assert DEFINITION_PATH.parent == Path(seia_evaluator.__file__).parent
    assert load_agent_definition() == DEFINITION_PATH.read_text(encoding="utf-8")
    assert AGENT_DEFINITION.startswith("# Definición del agente evaluador SEIA\n")


@pytest.mark.parametrize("marker", ["2161802015", "ST5", "Equinix", "Pudahuel"])
def test_the_definition_names_no_held_out_test_case(marker: str) -> None:
    assert marker not in AGENT_DEFINITION


async def test_instructions_are_the_definition_then_the_phase_and_only_the_selected_packs() -> None:
    selected = ContextPack(
        ContextPackMetadata("base-p2a", PackKind.SKILL, phases=frozenset({SeiaPhase.P2A_ICSARA_ROUND_ONE})),
        "CUERPO DEL PAQUETE ELEGIDO",
    )
    leaked = ContextPack(
        ContextPackMetadata("own-case", PackKind.CASE, derived_from_cases=frozenset({SYNTHETIC_EXPEDIENTE_ID})),
        "CUERPO DEL CASO EVALUADO",
    )
    other_phase = ContextPack(
        ContextPackMetadata("base-p2b", PackKind.SKILL, phases=frozenset({SeiaPhase.P2B_ADENDA_REVIEW})),
        "CUERPO DE OTRA FASE",
    )
    script = Script(call(ROUND_ONE_OUTPUT_TOOL, round_one_args(1)))

    await run_round_one(script, context_packs=(selected, leaked, other_phase))

    (_messages, info) = script.turns[0]
    assert info.instructions is not None
    assert info.instructions.startswith(AGENT_DEFINITION.strip())
    assert "Fase en curso: `p2a`" in info.instructions
    assert "CUERPO DEL PAQUETE ELEGIDO" in info.instructions
    assert "CUERPO DEL CASO EVALUADO" not in info.instructions
    assert "CUERPO DE OTRA FASE" not in info.instructions


async def test_the_round_one_prompt_restates_the_key_rules_after_the_filing() -> None:
    script = Script(call(ROUND_ONE_OUTPUT_TOOL, round_one_args(1)))

    await run_round_one(script)

    (prompt,) = [part.content for part in script.last_request_parts(0) if isinstance(part, UserPromptPart)]
    assert isinstance(prompt, str)
    assert prompt.endswith(ROUND_ONE_CLOSING_REMINDER)
    assert prompt.index(round_one_request().filing[-1].text) < prompt.index(ROUND_ONE_CLOSING_REMINDER)


# ── Round 1: output and retries ─────────────────────────────────────────────────


async def test_a_valid_round_one_output_comes_back_typed() -> None:
    script = Script(call(ROUND_ONE_OUTPUT_TOOL, round_one_args(1, 2)))

    result = await run_round_one(script)

    assert result == RoundOneEvaluation.model_validate(round_one_args(1, 2))
    assert [tool.name for tool in script.turns[0][1].output_tools] == [ROUND_ONE_OUTPUT_TOOL]


async def test_round_one_offers_the_model_no_tools() -> None:
    script = Script(call(ROUND_ONE_OUTPUT_TOOL, round_one_args(1)))

    await run_round_one(script)

    assert script.turns[0][1].function_tools == []


async def test_a_schema_invalid_output_is_sent_back_and_corrected() -> None:
    script = Script(
        call(ROUND_ONE_OUTPUT_TOOL, round_one_args(1, category="categoria_inventada")),
        call(ROUND_ONE_OUTPUT_TOOL, round_one_args(1)),
    )

    result = await run_round_one(script)

    assert result.observations[0].number == 1
    assert len(script.turns) == 2
    assert script.retry_prompts(1)


async def test_non_consecutive_numbering_is_retried_by_the_validator() -> None:
    script = Script(
        call(ROUND_ONE_OUTPUT_TOOL, round_one_args(1, 3)), call(ROUND_ONE_OUTPUT_TOOL, round_one_args(1, 2))
    )

    result = await run_round_one(script)

    assert [o.number for o in result.observations] == [1, 2]
    (retry,) = script.retry_prompts(1)
    assert "Numera" in str(retry.content)


async def test_an_insufficient_answer_in_round_one_is_retried_by_the_validator() -> None:
    script = Script(
        call(ROUND_ONE_OUTPUT_TOOL, round_one_args(1, category="respuesta_insuficiente")),
        call(ROUND_ONE_OUTPUT_TOOL, round_one_args(1)),
    )

    await run_round_one(script)

    (retry,) = script.retry_prompts(1)
    assert "ronda 2" in str(retry.content)


async def test_output_that_stays_invalid_gives_up_after_the_output_retries() -> None:
    script = Script(call(ROUND_ONE_OUTPUT_TOOL, round_one_args(2)))

    with pytest.raises(UnexpectedModelBehavior, match="retries"):
        await run_round_one(script)

    assert len(script.turns) == 1 + velum_settings().output_retries


# ── Round 2: the similar-projects tool ──────────────────────────────────────────


async def run_round_two(
    script: Script,
    *,
    similar_projects: SimilarProjectsFinder = placeholder_similar_projects,
    excluded_expedientes: frozenset[str] = frozenset(),
) -> ComplementaryIcsaraProposal | VerdictProposal:
    with round_two_agent.override(model=script.model):
        return await evaluate_round_two(
            round_two_request(),
            velum_settings(),
            unreachable_client(),
            limits=evaluator_limits(),
            similar_projects=similar_projects,
            excluded_expedientes=excluded_expedientes,
        )


def round_two_output() -> Step:
    return call(COMPLEMENTARY_ICSARA_OUTPUT_TOOL, complementary_args(follow_up_args("1.1", "reitera", 2)))


async def _unavailable_finder(
    query: SimilarProjectsQuery,
    *,
    excluded_expedientes: frozenset[str],
    filed_before: date | None,
    limit: int,
) -> list[SimilarProject]:
    raise SimilarProjectsUnavailableError("similar-projects unavailable in test")


async def test_an_unavailable_similar_projects_system_is_reported_and_the_run_completes() -> None:
    script = Script(call(TOOL, {"typology": "b.1"}), round_two_output())

    result = await run_round_two(script, similar_projects=_unavailable_finder)

    answer = tool_answer(script, 1)
    assert answer.available is False
    assert answer.projects == []
    assert "no los inventes" in answer.note
    assert isinstance(result, ComplementaryIcsaraProposal)


@pytest.mark.parametrize(
    "bad_args",
    [{"typology": "   "}, {"typology": "b.1", "limit": 0}, {"typology": "b.1", "limit": 11}],
    ids=["blank-typology", "limit-zero", "limit-over-max"],
)
async def test_bad_tool_arguments_are_retried_and_the_run_completes(bad_args: Args) -> None:
    script = Script(call(TOOL, bad_args), round_two_output())

    result = await run_round_two(script)

    (retry,) = script.retry_prompts(1)
    assert retry.tool_name == TOOL
    assert isinstance(result, ComplementaryIcsaraProposal)


class RecordingFinder:
    """A similar-projects finder that records what it was asked and returns fixed projects."""

    def __init__(self, projects: list[SimilarProject]) -> None:
        self.projects = projects
        self.calls: list[tuple[SimilarProjectsQuery, frozenset[str], date | None, int]] = []

    async def __call__(
        self,
        query: SimilarProjectsQuery,
        *,
        excluded_expedientes: frozenset[str],
        filed_before: date | None,
        limit: int,
    ) -> list[SimilarProject]:
        self.calls.append((query, excluded_expedientes, filed_before, limit))
        return self.projects


def precedent(expediente_id: str, filed_on: date | None) -> SimilarProject:
    return SimilarProject(expediente_id=expediente_id, name=f"Proyecto {expediente_id}", filed_on=filed_on)


async def test_the_tool_passes_the_denylist_and_cutoff_and_drops_denied_or_late_projects() -> None:
    finder = RecordingFinder(
        [
            precedent("denied-by-caller", date(2018, 1, 1)),
            precedent(SYNTHETIC_EXPEDIENTE_ID, date(2018, 1, 1)),
            precedent("filed-same-day", SYNTHETIC_FILED_ON),
            precedent("filed-later", date(2020, 1, 1)),
            precedent("filed-earlier", date(2018, 1, 1)),
            precedent("undated", None),
        ]
    )
    script = Script(call(TOOL, {"typology": "b.1", "region": "Metropolitana"}), round_two_output())

    await run_round_two(script, similar_projects=finder, excluded_expedientes=frozenset({"denied-by-caller"}))

    ((query, excluded, filed_before, limit),) = finder.calls
    assert query.typology == "b.1"
    assert query.region == "Metropolitana"
    assert excluded == {"denied-by-caller", SYNTHETIC_EXPEDIENTE_ID}
    assert filed_before == SYNTHETIC_FILED_ON
    assert limit == 5
    answer = tool_answer(script, 1)
    assert answer.available is True
    assert [p.expediente_id for p in answer.projects] == ["filed-earlier", "undated"]


async def test_a_model_that_calls_the_tool_forever_hits_the_usage_limit() -> None:
    script = Script(call(TOOL, {"typology": "b.1"}))

    with pytest.raises(UsageLimitExceeded):
        await run_round_two(script, similar_projects=RecordingFinder([]))


# ── Round 2: outputs ────────────────────────────────────────────────────────────


async def test_round_two_returns_a_complementary_icsara_in_phase_p2b() -> None:
    args = complementary_args(follow_up_args("1.1", "reitera", 2), follow_up_args("4.1", "nueva", None))
    script = Script(call(COMPLEMENTARY_ICSARA_OUTPUT_TOOL, args))

    result = await run_round_two(script)

    assert result == ComplementaryIcsaraProposal.model_validate(args)
    (_messages, info) = script.turns[0]
    assert {tool.name for tool in info.output_tools} == {COMPLEMENTARY_ICSARA_OUTPUT_TOOL, VERDICT_OUTPUT_TOOL}
    assert info.instructions is not None
    assert "Fase en curso: `p2b`" in info.instructions


async def test_round_two_returns_a_verdict_proposal() -> None:
    args = {
        "decision": "favorable_con_condiciones",
        "rationale": "La Adenda resuelve lo relevante.",
        "conditions": ["X"],
    }
    script = Script(call(VERDICT_OUTPUT_TOOL, args))

    result = await run_round_two(script)

    assert isinstance(result, VerdictProposal)
    assert result.decision is RecommendedDecision.FAVORABLE_WITH_CONDITIONS


@pytest.mark.parametrize(
    ("invalid", "message"),
    [
        (follow_up_args("1.1", "reitera", 99), "parent_number"),
        (follow_up_args("1.1", "complementa", None), "parent_number"),
        (follow_up_args("4.1", "nueva", 1), "nueva"),
    ],
    ids=["unknown-parent", "missing-parent", "new-with-parent"],
)
async def test_round_two_follow_ups_with_a_wrong_parent_are_retried(invalid: Args, message: str) -> None:
    script = Script(
        call(COMPLEMENTARY_ICSARA_OUTPUT_TOOL, complementary_args(invalid)),
        call(COMPLEMENTARY_ICSARA_OUTPUT_TOOL, complementary_args(follow_up_args("1.1", "reitera", 2))),
    )

    result = await run_round_two(script)

    assert isinstance(result, ComplementaryIcsaraProposal)
    assert len(script.turns) == 2
    (retry,) = script.retry_prompts(1)
    assert message in str(retry.content)
