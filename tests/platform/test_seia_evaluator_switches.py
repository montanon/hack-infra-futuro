"""The round-1 switches end to end (checks, consensus, verification) and on the command line, with
scripted models: no network."""

import json
from pathlib import Path

import pydantic_ai.models
import pytest
from pydantic_ai import UnexpectedModelBehavior, UsageLimitExceeded
from pydantic_ai.messages import ModelMessage, ModelResponse, ToolCallPart, UserPromptPart
from pydantic_ai.models.function import AgentInfo
from pydantic_ai.usage import RequestUsage

from platform_api.services.seia_evaluator import run_round_one as round_one_cli
from platform_api.services.seia_evaluator.evaluation_contracts import RoundOneEvaluation
from platform_api.services.seia_evaluator.round_one_pipeline import RoundOneOptions
from platform_api.services.seia_evaluator.run_record import RunRecord
from platform_api.services.seia_evaluator.seia_evaluator_agent import (
    ROUND_ONE_CLOSING_REMINDER,
    ROUND_ONE_OUTPUT_TOOL,
    evaluate_round_one,
    round_one_agent,
)
from platform_api.services.seia_evaluator.verification import VERIFICATION_OUTPUT_TOOL, verifier_agent
from tests.platform.seia_evaluator_support import (
    Args,
    Script,
    Step,
    call,
    evaluator_limits,
    round_one_request,
    unreachable_client,
    velum_settings,
)

pytestmark = pytest.mark.anyio

GENERATORS = "Se solicita detallar la potencia y las horas de operación de los generadores de respaldo."
GENERATORS_AGAIN = "Se solicita indicar las horas de operación y la potencia del generador de respaldo."
WATER = "Se solicita presentar el balance hídrico del agua de enfriamiento."
WATER_AGAIN = "Se solicita presentar un balance hídrico del agua usada en el enfriamiento."
STRAY = "Se solicita revisar la Tabla 9-9 de superficies."
LONE = "Se solicita describir el paisajismo."


@pytest.fixture
def anyio_backend() -> str:
    return "asyncio"


@pytest.fixture(autouse=True)
def block_model_requests(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(pydantic_ai.models, "ALLOW_MODEL_REQUESTS", False)


def observation(summary: str, *, reference: str = "Capítulo 1 Descripción del proyecto", **extra: str) -> Args:
    return {
        "number": 1,
        "chapter": "Descripción de proyecto",
        "category": "aclaracion_o_estudio",
        "summary": summary,
        "filing_reference": reference,
    } | extra


def icsara(*observations: Args) -> Args:
    numbered = [o | {"number": n} for n, o in enumerate(observations, start=1)]
    return {"summary": "La DIA requiere precisar los generadores.", "observations": numbered}


def answer(args: Args, *, input_tokens: int = 100, output_tokens: int = 0) -> Step:
    def step(_messages: list[ModelMessage], _info: AgentInfo) -> ModelResponse:
        usage = RequestUsage(input_tokens=input_tokens, output_tokens=output_tokens)
        return ModelResponse(parts=[ToolCallPart(ROUND_ONE_OUTPUT_TOOL, args)], usage=usage)

    return step


def verdicts(*pairs: tuple[int, bool]) -> Args:
    return {"verdicts": [{"number": n, "supported": ok, "reason": f"motivo {n}"} for n, ok in pairs]}


def rejecting(summary: str) -> Step:
    """A verifier that rejects the observation with ``summary`` and supports the others, whatever their numbers."""

    def step(messages: list[ModelMessage], _info: AgentInfo) -> ModelResponse:
        (prompt,) = [p.content for p in messages[-1].parts if isinstance(p, UserPromptPart)]
        sent = [json.loads(line) for line in str(prompt).split("\n") if line.startswith('{"')]
        return ModelResponse(
            parts=[
                ToolCallPart(
                    VERIFICATION_OUTPUT_TOOL, verdicts(*((o["number"], o["summary"] != summary) for o in sent))
                )
            ]
        )

    return step


# Concurrent calls reach the scripted model in any order (Pydantic AI runs sync functions in threads),
# so agreeing runs repeat the same text and the tests do not depend on which run got which answer.
STRAY_OBSERVATION = observation(STRAY, reference="Capítulo 1, Tabla 9-9")
THREE_RUNS = (
    answer(icsara(observation(GENERATORS), observation(WATER), STRAY_OBSERVATION)),
    answer(icsara(observation(GENERATORS), observation(LONE))),
    answer(icsara(observation(WATER), STRAY_OBSERVATION)),
)


async def run(
    script: Script, options: RoundOneOptions, *, verifier: Script | None = None, record: RunRecord | None = None
) -> RoundOneEvaluation:
    with round_one_agent.override(model=script.model), verifier_agent.override(model=(verifier or script).model):
        return await evaluate_round_one(
            round_one_request(),
            velum_settings(),
            unreachable_client(),
            limits=evaluator_limits(),
            options=options,
            record=record,
            context_packs=(),
        )


def prompt_of(script: Script, turn: int = 0) -> str:
    (prompt,) = [p.content for p in script.last_request_parts(turn) if isinstance(p, UserPromptPart)]
    return str(prompt)


# ── Checks ──────────────────────────────────────────────────────────────────────


async def test_checks_put_their_evidence_between_the_filing_and_the_closing_reminder() -> None:
    script = Script(call(ROUND_ONE_OUTPUT_TOOL, icsara(observation(GENERATORS))))
    record = RunRecord()

    await run(script, RoundOneOptions(checks=True), record=record)

    prompt = prompt_of(script)
    evidence = prompt.index("## Evidencia: chequeos deterministas")
    assert prompt.index(round_one_request().filing[1].text) < evidence < prompt.index(ROUND_ONE_CLOSING_REMINDER)
    assert "`fase-de-construccion` (RSEIA art. 19 letra a.5" in prompt
    assert record.checks is not None
    assert "fase-de-construccion" in record.checks.possibly_missing


async def test_without_checks_the_prompt_has_no_evidence() -> None:
    script = Script(call(ROUND_ONE_OUTPUT_TOOL, icsara(observation(GENERATORS))))
    record = RunRecord()

    await run(script, RoundOneOptions(), record=record)

    assert "## Evidencia" not in prompt_of(script)
    assert record.checks is None


# ── Consensus ───────────────────────────────────────────────────────────────────


async def test_consensus_runs_n_calls_that_share_one_usage_and_merges_them() -> None:
    script = Script(*THREE_RUNS)
    record = RunRecord()

    result = await run(script, RoundOneOptions(consensus=3), record=record)

    assert sorted(o.summary for o in result.observations) == sorted([GENERATORS, WATER, STRAY])
    assert [o.number for o in result.observations] == [1, 2, 3]
    assert len(script.turns) == record.usage.requests == 3
    assert record.usage.input_tokens == 300
    assert sorted(r.call for r in record.requests) == ["round_one[0]", "round_one[1]", "round_one[2]"]
    assert record.consensus is not None
    assert sorted(record.consensus.observations_per_run) == [2, 2, 3]
    assert (record.consensus.kept, record.consensus.kept_by_agreement) == (3, 3)


async def test_the_token_cap_counts_every_consensus_call_together() -> None:
    """Each call's 1.1M tokens fits the 3M cap on its own; the three together pass it."""
    script = Script(answer(icsara(observation(GENERATORS)), input_tokens=800_000, output_tokens=300_000))

    with pytest.raises(UsageLimitExceeded, match="total_tokens_limit of 3000000"):
        await run(script, RoundOneOptions(consensus=3))


async def test_consensus_leaves_out_a_run_with_invalid_output() -> None:
    bad_numbers = answer({"summary": "s", "observations": [observation(LONE) | {"number": 5}]})
    script = Script(THREE_RUNS[0], THREE_RUNS[2], bad_numbers)
    record = RunRecord()

    result = await run(script, RoundOneOptions(consensus=3), record=record)

    assert sorted(o.summary for o in result.observations) == sorted([WATER, STRAY])
    assert record.consensus is not None
    assert (record.consensus.runs_ok, record.consensus.runs_failed) == (2, 1)


async def test_consensus_fails_when_every_run_fails() -> None:
    script = Script(answer({"summary": "s", "observations": [observation(LONE) | {"number": 5}]}))

    with pytest.raises(UnexpectedModelBehavior):
        await run(script, RoundOneOptions(consensus=2))


# ── Verification ────────────────────────────────────────────────────────────────


async def test_verification_drops_missing_references_first_then_what_the_model_rejects() -> None:
    script = Script(
        answer(
            icsara(
                observation(GENERATORS),
                observation(STRAY, reference="Capítulo 1, Tabla 9-9"),
                observation(WATER, reference="Capítulo 4 Antecedentes art. 11"),
                observation(LONE),
            )
        )
    )
    verifier = Script(call(VERIFICATION_OUTPUT_TOOL, verdicts((1, True), (3, False), (4, True))))
    record = RunRecord()

    result = await run(script, RoundOneOptions(verify=True), verifier=verifier, record=record)

    assert [(o.number, o.summary) for o in result.observations] == [(1, GENERATORS), (2, LONE)]
    sent = prompt_of(verifier)
    assert GENERATORS in sent
    assert STRAY not in sent
    assert round_one_request().filing[1].text in sent
    assert record.verification is not None
    assert (record.verification.dropped_by_reference, record.verification.dropped_by_model) == (1, 1)
    assert (record.verification.sent_to_model, record.verification.without_verdict, record.verification.kept) == (
        3,
        0,
        2,
    )
    assert [(d.stage, d.observation.summary) for d in record.dropped] == [("reference", STRAY), ("model", WATER)]
    assert "tabla 9-9" in record.dropped[0].reason
    assert [r.call for r in record.requests] == ["round_one", "verify"]


async def test_verification_makes_no_call_when_nothing_is_left_to_check() -> None:
    script = Script(answer(icsara(observation(STRAY, reference="Capítulo 1, Tabla 9-9"))))
    verifier = Script(call(VERIFICATION_OUTPUT_TOOL, verdicts()))

    result = await run(script, RoundOneOptions(verify=True), verifier=verifier)

    assert result.observations == []
    assert verifier.turns == []


# ── All switches on the command line ────────────────────────────────────────────


def test_the_command_line_runs_every_switch_together(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    request_path = tmp_path / "request.json"
    request_path.write_text(round_one_request().model_dump_json(), encoding="utf-8")
    output = tmp_path / "runs" / "all.json"
    monkeypatch.setattr(round_one_cli, "get_model_endpoint_settings", velum_settings)
    monkeypatch.setattr(round_one_cli, "get_seia_evaluator_settings", evaluator_limits)
    script = Script(*THREE_RUNS)
    verifier = Script(rejecting(WATER))

    with round_one_agent.override(model=script.model), verifier_agent.override(model=verifier.model):
        round_one_cli.main(
            [str(request_path), str(output), "--input", "dedupe", "--checks", "--consensus", "3", "--verify"]
        )

    written = RoundOneEvaluation.model_validate_json(output.read_text(encoding="utf-8"))
    assert [o.summary for o in written.observations] == [GENERATORS]
    meta = json.loads(round_one_cli.meta_path(output).read_text(encoding="utf-8"))
    assert meta["switches"] == {"input": "dedupe", "checks": True, "consensus": 3, "verify": True}
    assert sorted(meta["consensus"]["observations_per_run"]) == [2, 2, 3]
    assert meta["verification"]["dropped_by_reference"] == meta["verification"]["dropped_by_model"] == 1
    assert meta["checks"]["applicable"] is True
    (attempt,) = meta["attempts"]
    assert attempt["usage"]["requests"] == 4
    assert attempt["observations"] == 1
    text = json.dumps(meta, ensure_ascii=False)
    assert GENERATORS not in text
    assert round_one_request().filing[1].text not in text
    dropped = json.loads(round_one_cli.dropped_path(output).read_text(encoding="utf-8"))
    assert [d["stage"] for d in dropped] == ["reference", "model"]


def test_consensus_needs_a_positive_count(tmp_path: Path) -> None:
    with pytest.raises(SystemExit):
        round_one_cli.main([str(tmp_path / "r.json"), str(tmp_path / "o.json"), "--consensus", "0"])
