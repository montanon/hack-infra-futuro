"""Red-first tests for HIF-264: verifier verdict validation, page checks without page marks, and real consensus."""

import pydantic_ai.models
import pytest
from pydantic_ai import UnexpectedModelBehavior
from pydantic_ai.messages import UserPromptPart

from platform_api.services.seia_evaluator.consensus import merge_by_consensus
from platform_api.services.seia_evaluator.context_packs import ContextPackSelector
from platform_api.services.seia_evaluator.evaluation_contracts import (
    Confidence,
    FilingSection,
    Observation,
    ObservationCategory,
    ObservationVerdict,
    RoundOneEvaluation,
    RoundOneRequest,
    SeiaPhase,
    VerificationReport,
)
from platform_api.services.seia_evaluator.round_one_pipeline import RoundOneOptions
from platform_api.services.seia_evaluator.run_record import RunRecord
from platform_api.services.seia_evaluator.seia_evaluator_agent import (
    ROUND_ONE_OUTPUT_TOOL,
    evaluate_round_one,
    round_one_agent,
)
from platform_api.services.seia_evaluator.seia_evaluator_tools import SeiaEvaluatorDeps
from platform_api.services.seia_evaluator.similar_projects import placeholder_similar_projects
from platform_api.services.seia_evaluator.verification import (
    VERIFICATION_OUTPUT_TOOL,
    FilingIndex,
    check_reference,
    verification_prompt,
    verifier_agent,
    verify_evaluation,
)
from tests.platform.seia_evaluator_support import (
    Args,
    Script,
    call,
    evaluator_limits,
    project,
    round_one_request,
    unreachable_client,
    velum_settings,
)

pytestmark = pytest.mark.anyio

GENERATORS = "Se solicita detallar la potencia y las horas de operación de los generadores de respaldo."
GENERATORS_AGAIN = "Se solicita indicar las horas de operación y la potencia del generador de respaldo."
WATER = "Se solicita presentar el balance hídrico del agua de enfriamiento."
STRAY = "Se solicita revisar la Tabla 9-9 de superficies."
NOISE = "Se solicita rehacer la modelación de ruido de la fase de construcción."
RAINWATER = "Se solicita describir el sistema de infiltración de aguas lluvia."


@pytest.fixture
def anyio_backend() -> str:
    return "asyncio"


@pytest.fixture(autouse=True)
def block_model_requests(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(pydantic_ai.models, "ALLOW_MODEL_REQUESTS", False)


def obs_args(summary: str, *, reference: str = "Capítulo 1 Descripción del proyecto", **extra: str) -> Args:
    return {
        "number": 1,
        "chapter": "Descripción de proyecto",
        "category": "aclaracion_o_estudio",
        "summary": summary,
        "filing_reference": reference,
    } | extra


def icsara_args(*observations: Args) -> Args:
    numbered = [o | {"number": n} for n, o in enumerate(observations, start=1)]
    return {"summary": "La DIA requiere precisar los generadores.", "observations": numbered}


def verdicts_args(*pairs: tuple[int, bool]) -> Args:
    return {"verdicts": [{"number": n, "supported": ok, "reason": f"motivo {n}"} for n, ok in pairs]}


def obs(
    summary: str,
    *,
    number: int = 1,
    chapter: str = "Descripción de proyecto",
    confidence: Confidence = Confidence.MEDIUM,
    reference: str | None = "Capítulo 1 Descripción del proyecto",
) -> Observation:
    return Observation(
        number=number,
        chapter=chapter,
        category=ObservationCategory.CLARIFICATION_OR_STUDY,
        summary=summary,
        filing_reference=reference,
        confidence=confidence,
    )


def evaluation(*observations: Observation) -> RoundOneEvaluation:
    numbered = [o.model_copy(update={"number": n}) for n, o in enumerate(observations, start=1)]
    return RoundOneEvaluation(summary=f"Síntesis de {len(numbered)}", observations=numbered)


async def run_round_one(
    script: Script,
    options: RoundOneOptions,
    *,
    verifier: Script | None = None,
    record: RunRecord | None = None,
    request: RoundOneRequest | None = None,
) -> RoundOneEvaluation:
    with round_one_agent.override(model=script.model), verifier_agent.override(model=(verifier or script).model):
        return await evaluate_round_one(
            request or round_one_request(),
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


# ── Verifier output validation ──────────────────────────────────────────────────


async def test_verifier_retries_when_verdicts_are_empty_and_succeeds_once_complete() -> None:
    script = Script(call(ROUND_ONE_OUTPUT_TOOL, icsara_args(obs_args(GENERATORS), obs_args(WATER))))
    verifier = Script(
        call(VERIFICATION_OUTPUT_TOOL, verdicts_args()),
        call(VERIFICATION_OUTPUT_TOOL, verdicts_args((1, True), (2, False))),
    )
    record = RunRecord()

    result = await run_round_one(script, RoundOneOptions(verify=True), verifier=verifier, record=record)

    assert len(verifier.turns) == 2
    assert verifier.retry_prompts(1)
    assert [(o.number, o.summary) for o in result.observations] == [(1, GENERATORS)]
    assert record.verification is not None
    assert (record.verification.dropped_by_model, record.verification.without_verdict, record.verification.kept) == (
        1,
        0,
        1,
    )


@pytest.mark.parametrize(
    "bad_verdicts",
    [
        verdicts_args((1, True)),
        verdicts_args((1, True), (2, True)),
        verdicts_args((1, True), (1, False), (3, True)),
        verdicts_args((1, True), (3, True), (99, True)),
    ],
    ids=["missing-verdict", "misnumbered-after-ref-drop", "duplicate-number", "extra-number"],
)
async def test_verifier_retries_when_verdicts_are_missing_or_misnumbered(bad_verdicts: Args) -> None:
    # Observation 2 (STRAY) is dropped by reference check, so sent numbers are 1 and 3.
    script = Script(
        call(
            ROUND_ONE_OUTPUT_TOOL,
            icsara_args(obs_args(GENERATORS), obs_args(STRAY, reference="Capítulo 1, Tabla 9-9"), obs_args(WATER)),
        )
    )
    verifier = Script(
        call(VERIFICATION_OUTPUT_TOOL, bad_verdicts),
        call(VERIFICATION_OUTPUT_TOOL, verdicts_args((1, True), (3, False))),
    )

    result = await run_round_one(script, RoundOneOptions(verify=True), verifier=verifier)

    assert len(verifier.turns) == 2
    assert verifier.retry_prompts(1)
    assert [(o.number, o.summary) for o in result.observations] == [(1, GENERATORS)]


@pytest.mark.parametrize(
    "bad_verdicts",
    [verdicts_args(), verdicts_args((1, True)), verdicts_args((2, True), (9, True))],
    ids=["empty", "partial", "misnumbered"],
)
async def test_verifier_fails_explicitly_when_verdicts_stay_invalid(bad_verdicts: Args) -> None:
    script = Script(call(ROUND_ONE_OUTPUT_TOOL, icsara_args(obs_args(GENERATORS), obs_args(WATER))))
    verifier = Script(call(VERIFICATION_OUTPUT_TOOL, bad_verdicts))

    with pytest.raises(UnexpectedModelBehavior):
        await run_round_one(script, RoundOneOptions(verify=True), verifier=verifier)

    assert len(verifier.turns) == 1 + velum_settings().output_retries


async def test_verify_evaluation_fails_explicitly_when_callback_returns_incomplete_verdicts() -> None:
    ev = evaluation(obs(GENERATORS), obs(WATER))

    async def incomplete(_prompt: str) -> VerificationReport:
        return VerificationReport(verdicts=[ObservationVerdict(number=1, supported=True, reason="ok")])

    with pytest.raises(UnexpectedModelBehavior):
        await verify_evaluation(ev, round_one_request(), incomplete)


async def test_verifier_agent_validates_numbers_from_prompt_when_called_directly() -> None:
    request = round_one_request()
    prompt = verification_prompt(request, [obs(GENERATORS, number=1), obs(WATER, number=3)], [])
    deps = SeiaEvaluatorDeps(
        context_packs=(),
        selector=ContextPackSelector.for_project(request.project, SeiaPhase.P2A_ICSARA_ROUND_ONE, frozenset()),
        similar_projects=placeholder_similar_projects,
        excluded_expedientes=frozenset(),
        filed_before=request.project.filed_on,
    )
    verifier = Script(
        call(VERIFICATION_OUTPUT_TOOL, verdicts_args((1, True), (2, True))),
        call(VERIFICATION_OUTPUT_TOOL, verdicts_args((1, True), (3, True))),
    )

    result = await verifier_agent.run(prompt, model=verifier.model, deps=deps)

    assert len(verifier.turns) == 2
    assert [v.number for v in result.output.verdicts] == [1, 3]


# ── Page references without [página N] marks ────────────────────────────────────


def test_reference_check_skips_page_locators_when_filing_has_no_page_marks() -> None:
    request = RoundOneRequest(
        project=project(),
        filing=[FilingSection(chapter="Capítulo 1", text="1.2.4 Obras\nTabla 1-5: superficies.")],
    )
    index = FilingIndex.of(request)

    page_only = check_reference("pág. 12", index)
    assert (page_only.found, page_only.missing, page_only.all_missing) == ((), (), False)

    chapter_and_page = check_reference("Capítulo 1, pág. 12", index)
    assert (chapter_and_page.found, chapter_and_page.missing, chapter_and_page.all_missing) == ((), (), False)

    table_and_page = check_reference("Capítulo 1, Tabla 1-5, pág. 12", index)
    assert (table_and_page.found, table_and_page.missing, table_and_page.all_missing) == (("tabla 1-5",), (), False)

    missing_table_and_page = check_reference("Capítulo 1, Tabla 9-9, pág. 12", index)
    assert (missing_table_and_page.found, missing_table_and_page.missing, missing_table_and_page.all_missing) == (
        (),
        ("tabla 9-9",),
        True,
    )


def test_reference_check_still_rejects_missing_pages_when_filing_has_page_marks() -> None:
    request = RoundOneRequest(
        project=project(),
        filing=[FilingSection(chapter="Capítulo 1", text="[página 1]\nObras\n[página 2]\nEquipos")],
    )
    check = check_reference("Capítulo 1, pág. 12", FilingIndex.of(request))

    assert (check.found, check.missing, check.all_missing) == ((), ("página 12",), True)


async def test_verification_keeps_page_references_when_dia_has_no_page_marks() -> None:
    script = Script(call(ROUND_ONE_OUTPUT_TOOL, icsara_args(obs_args(GENERATORS, reference="Capítulo 1, pág. 12"))))
    verifier = Script(call(VERIFICATION_OUTPUT_TOOL, verdicts_args((1, True))))
    record = RunRecord()

    result = await run_round_one(script, RoundOneOptions(verify=True), verifier=verifier, record=record)

    assert [(o.number, o.summary) for o in result.observations] == [(1, GENERATORS)]
    assert record.verification is not None
    assert (record.verification.dropped_by_reference, record.verification.sent_to_model, record.verification.kept) == (
        0,
        1,
        1,
    )
    assert "página 12" not in prompt_of(verifier)


# ── Consensus requires real agreement; alta only breaks ties ───────────────────


def test_consensus_drops_single_run_observations_even_with_high_confidence() -> None:
    runs = [
        evaluation(obs(GENERATORS, confidence=Confidence.MEDIUM), obs(RAINWATER, confidence=Confidence.HIGH)),
        evaluation(obs(GENERATORS_AGAIN, confidence=Confidence.MEDIUM)),
        evaluation(obs(NOISE, confidence=Confidence.HIGH)),
    ]

    merged, stats = merge_by_consensus(runs, runs_requested=3)

    assert [o.summary for o in merged.observations] == [GENERATORS]
    assert (stats.kept, stats.kept_by_agreement, stats.kept_by_confidence_only) == (1, 1, 0)
    assert stats.min_agreeing_runs == 2


def test_consensus_uses_high_confidence_only_to_break_ties_in_agreed_clusters() -> None:
    runs = [
        evaluation(obs(GENERATORS, confidence=Confidence.MEDIUM), obs(RAINWATER, confidence=Confidence.HIGH)),
        evaluation(obs(GENERATORS_AGAIN, confidence=Confidence.HIGH)),
    ]

    merged, stats = merge_by_consensus(runs, runs_requested=2)

    assert [o.summary for o in merged.observations] == [GENERATORS_AGAIN]
    assert merged.observations[0].confidence is Confidence.HIGH
    assert (stats.kept, stats.kept_by_agreement, stats.kept_by_confidence_only) == (1, 1, 0)


def test_consensus_rejects_fewer_than_two_surviving_runs() -> None:
    lone = evaluation(obs(GENERATORS, confidence=Confidence.HIGH), obs(RAINWATER, confidence=Confidence.HIGH))

    with pytest.raises(ValueError, match="2"):
        merge_by_consensus([lone], runs_requested=3)

    with pytest.raises(ValueError, match="2"):
        merge_by_consensus([], runs_requested=2)


async def test_consensus_pipeline_fails_when_only_one_run_survives() -> None:
    good = call(ROUND_ONE_OUTPUT_TOOL, icsara_args(obs_args(GENERATORS, confidence="alta")))
    bad = call(ROUND_ONE_OUTPUT_TOOL, {"summary": "s", "observations": [obs_args(WATER) | {"number": 5}]})
    script = Script(good, bad)

    with pytest.raises(ValueError, match="2"):
        await run_round_one(script, RoundOneOptions(consensus=3))
