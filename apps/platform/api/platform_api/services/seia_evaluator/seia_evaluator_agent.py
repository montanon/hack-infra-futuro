"""The SEIA evaluator agent loop: the SEA's answer to a Titular's filing (round 1) and to its Adenda (round 2).

Two actors meet in the SEIA (Sistema de Evaluación de Impacto Ambiental, Chile). The **Titular** (a
private project owner) files a DIA or an EIA and later answers with Adendas. The **SEA** (Servicio de
Evaluación Ambiental) consolidates the observations of the OAECA into an ICSARA, and finally writes
the ICE on which the RCA is decided. This agent plays the SEA evaluator. How it must behave lives in
``SEIA_EVALUATOR_AGENT_DEFINITION.md`` (Spanish; it is the system prompt). This module is only the loop.

Glossary
--------
From ``.agents/skills/corpus/seia/overview.md`` (confidence: official).

- **DIA**, Declaración de Impacto Ambiental: sworn statement that the project produces none of the
  art. 11 effects of Ley 19.300. 60-day evaluation.
- **EIA**, Estudio de Impacto Ambiental: full study, required when the project produces at least one
  art. 11 effect. 120-day evaluation.
- **ECC**, efectos, características o circunstancias of Ley 19.300 art. 11; any one of them means EIA.
- **Pertinencia**, consulta de pertinencia: voluntary question to the SEA on whether a project or a
  modification must enter the SEIA (RSEIA art. 26).
- **ICSARA**, Informe Consolidado de Solicitud de Aclaraciones, Rectificaciones o Ampliaciones: the
  SEA's consolidated questions to the Titular.
- **Adenda**: the Titular's answer to an ICSARA.
- **ICSARA complementario**: the second ICSARA, issued after reviewing the Adenda.
- **Adenda complementaria**: the Titular's answer to the ICSARA complementario.
- **ICE**, Informe Consolidado de Evaluación: the report the decision must be based on (Ley art. 9 bis).
- **RCA**, Resolución de Calificación Ambiental: the decision (favourable, favourable with conditions,
  or unfavourable).
- **PAC**, Participación Ciudadana: the public observation period.
- **PCPI**, Proceso de Consulta a Pueblos Indígenas (ILO Convention 169).
- **PAS**, Permiso Ambiental Sectorial: sectoral permits granted through the SEIA.
- **OAECA**, Órganos de la Administración del Estado con Competencia Ambiental: the sectoral agencies
  that review the DIA/EIA and the Adendas and issue the PAS.
- **Titular** (proponente): the project owner who files the DIA or EIA.

Every plazo is in días hábiles (Ley 19.300 art. 88; RSEIA art. 23).

Example workflow: Cerrillos Data Center
---------------------------------------
From ``.agents/skills/corpus/seia/benchmark-cases.md`` section 1 (a DIA, id_expediente 2143763121,
typology b1, Cerrillos and San Bernardo, Región Metropolitana)::

    2019-07-17  Titular  -> SEA      DIA filed                     (this agent's round-1 input)
    2019-08-29  SEA      -> Titular  ICSARA                        (round-1 output: RoundOneEvaluation)
    2019-10-30  Titular  -> SEA      Adenda                        (round-2 input, with the ICSARA)
    2019-12-09  SEA      -> Titular  ICSARA complementario         (round-2 output: ComplementaryIcsaraProposal)
    2020-01-22  Titular  -> SEA      Adenda complementaria
    2020-02-07  SEA                  ICE                           (round-2 alternative: VerdictProposal)
    2020-02-25  Comisión de Evaluación  RCA 127/2020, approved

An expediente on the SEIA website
---------------------------------
URL patterns from ``benchmark-cases.md`` and ``expediente-anatomy.md``, shown for Cerrillos::

    ficha       https://seia.sea.gob.cl/expediente/ficha/fichaPrincipal.php?modo=normal&id_expediente=2143763121
    documents   https://seia.sea.gob.cl/expediente/expedientesEvaluacion.php?modo=ficha&id_expediente=2143763121
    appeals     https://seia.sea.gob.cl/expediente/expedientesRecursos.php?modo=ficha&id_expediente=2143763121
    Plazos      https://seia.sea.gob.cl/expediente/newPlazos.php?modo=ficha&id_expediente=2143763121

The document index is an event log, one row per document, oldest first (No., official number, Folio,
Documento, Remitido por, Destinado A, Fecha). Documents download from:

    ICSARA, DIA chapters, annexes   https://seia.sea.gob.cl/archivos/<yyyy>/<mm>/<dd>/<name>.pdf (or .zip)
    ICSARA complementario           https://firma.sea.gob.cl/publicaciones/<yyyy>/<mm>/<dd>/<ts>_<id>
    DIA form, notifications         https://seia.sea.gob.cl/documentos/documento.php?idDocumento=<id>
    DIA form as XML                 https://infofirma.sea.gob.cl/DocumentosSEA/getXmlFile?docId=<yyyy/mm/dd/uuid>

A DIA's ICSARA groups its observations by the 11 DIA chapters: 1 Descripción de proyecto;
2 Normativa Ambiental Aplicable; 3 Permisos Ambientales Sectoriales; 4 Antecedentes que justifiquen
la inexistencia de efectos, características o circunstancias (art. 11); 5 Plan de prevención de
contingencias y de emergencias; 6 Ficha resumen para cada fase del proyecto; 7 Relación con los
planes de desarrollo comunal; 8 Relación con las políticas, planes y programas de desarrollo
regional; 9 Compatibilidad territorial del proyecto; 10 Compromisos Voluntarios; 11 Otras
consideraciones relacionadas con el proceso de evaluación. Round 1 numbers observations 1..n across
chapters; the ICSARA complementario numbers them N.M per chapter and adds Participación Ciudadana.

Where a development agent finds knowledge
-----------------------------------------
- ``.agents/skills/corpus/seia/`` (start at ``README.md``): procedure, deadlines, expediente
  anatomy, benchmark cases and gold labels, each with sources and confidence.
- ``data/seia/`` (private submodule; read ``README.md``, ``index.csv`` and the manifests). It holds
  personal data: copy nothing from it into this public repository, only paths.
- This folder: ``SEIA_EVALUATOR_AGENT_DEFINITION.md`` (the behaviour) and
  ``SEIA_EVALUATOR_DEVELOPER_GUIDE.md`` (architecture, tests, extension, open points).

The model comes only from ``platform_api.services.llm.responses_model`` (ADR-0026, ADR-0035), for the
endpoint ``PLATFORM_LLM_PROVIDER`` selects; ``SeiaEvaluatorSettings`` bounds every run (tokens, time).
"""

import asyncio
from collections.abc import Awaitable

import httpx2
from pydantic_ai import Agent, AgentRetries, ModelRetry, RunContext, ToolOutput
from pydantic_ai.models import Model
from pydantic_ai.usage import UsageLimits

from platform_api.services.llm import responses_model
from platform_api.services.seia_evaluator.agent_definition import AGENT_DEFINITION
from platform_api.services.seia_evaluator.context_packs import (
    CONTEXT_PACKS,
    ContextPack,
    ContextPackSelector,
    render_context_packs,
    select_context_packs,
)
from platform_api.services.seia_evaluator.evaluation_contracts import (
    ComplementaryIcsaraProposal,
    FollowUpKind,
    ObservationCategory,
    ProjectProfile,
    RoundOneEvaluation,
    RoundOneRequest,
    RoundTwoEvaluation,
    RoundTwoRequest,
    SeiaPhase,
    VerdictProposal,
    VerificationReport,
)
from platform_api.services.seia_evaluator.filing_dedupe import InputVariant, prepare_round_one_request
from platform_api.services.seia_evaluator.round_one_pipeline import (
    RoundOneOptions,
    check_evidence,
    run_round_one_calls,
)
from platform_api.services.seia_evaluator.run_record import RunRecord, run_recorded
from platform_api.services.seia_evaluator.seia_evaluator_tools import SeiaEvaluatorDeps, seia_evaluator_toolset
from platform_api.services.seia_evaluator.similar_projects import SimilarProjectsFinder, placeholder_similar_projects
from platform_api.services.seia_evaluator.verification import verifier_agent
from platform_api.settings import ModelEndpointSettings, SeiaEvaluatorSettings, get_seia_evaluator_settings

# Round 2 may call the similar-projects tool: one or two tool calls and an output call; a few retries
# fit, a looping model does not. Round 1 has no tool, so it is one request plus its output retries.
ROUND_TWO_REQUEST_LIMIT = 8
ROUND_TWO_TOOL_CALLS_LIMIT = 4

ROUND_ONE_OUTPUT_TOOL = "entregar_icsara"
COMPLEMENTARY_ICSARA_OUTPUT_TOOL = "entregar_icsara_complementario"
VERDICT_OUTPUT_TOOL = "proponer_veredicto"

# A filing can run to hundreds of thousands of tokens, which pushes the definition far back in the
# context; the key rules are restated after it, where the model reads them last.
ROUND_ONE_CLOSING_REMINDER = (
    "Fin de la presentación. Antes de llamar a "
    f"`{ROUND_ONE_OUTPUT_TOOL}`, recuerda la definición: recorre los 11 capítulos del ICSARA con la "
    "lista de revisión de la sección 11, con la pasada formal y la de evaluador en cada uno; todo "
    "capítulo lleva observaciones y la mayoría son pedidos de criterio con `aclaracion_o_estudio`, "
    "uno concreto por observación (reglas 11, 12 y 19); cada pedido va una sola vez, en el capítulo "
    "que lo posee según la tabla de la sección 6, y la ficha resumen lleva solo el pedido de "
    "actualizarla (regla 16); elige la categoría en el orden de la sección 6; no observes erratas, "
    "artefactos de la extracción (tablas o fichas que parecen vacías), formularios en blanco por "
    "diseño, campos del sistema ni adjuntos declarados (reglas 13, 14 y 17); todo defecto detectable "
    "cita el texto tal como está (regla 18); cita `legal_basis` solo si el artículo regula el objeto "
    "(regla 5); el `summary` nombra los temas principales de los pedidos (regla 15)."
)

PHASE_LABELS = {
    SeiaPhase.P2A_ICSARA_ROUND_ONE: "ICSARA ronda 1",
    SeiaPhase.P2B_ADENDA_REVIEW: "revisión de Adenda",
}

round_one_agent: Agent[SeiaEvaluatorDeps, RoundOneEvaluation] = Agent(
    None,
    deps_type=SeiaEvaluatorDeps,
    output_type=ToolOutput(RoundOneEvaluation, name=ROUND_ONE_OUTPUT_TOOL),
    instructions=AGENT_DEFINITION,
    # No tools while the similar-projects finder is a placeholder: each tool round trip resends the
    # whole filing, for an answer that is always "unavailable".
    defer_model_check=True,
    name="seia_evaluator_round_one",
)

round_two_agent: Agent[SeiaEvaluatorDeps, RoundTwoEvaluation] = Agent(
    None,
    deps_type=SeiaEvaluatorDeps,
    output_type=[
        ToolOutput(ComplementaryIcsaraProposal, name=COMPLEMENTARY_ICSARA_OUTPUT_TOOL),
        ToolOutput(VerdictProposal, name=VERDICT_OUTPUT_TOOL),
    ],
    instructions=AGENT_DEFINITION,
    toolsets=[seia_evaluator_toolset],
    defer_model_check=True,
    name="seia_evaluator_round_two",
)


def phase_and_context_packs(ctx: RunContext[SeiaEvaluatorDeps]) -> str:
    """Appended after the definition: the phase in course and the context packs selected for the project."""
    selector = ctx.deps.selector
    phase_line = f"Fase en curso: `{selector.phase}` ({PHASE_LABELS.get(selector.phase, selector.phase)})."
    packs = render_context_packs(select_context_packs(ctx.deps.context_packs, selector))
    return f"{phase_line}\n\n{packs}" if packs else phase_line


round_one_agent.instructions(phase_and_context_packs)
round_two_agent.instructions(phase_and_context_packs)


@round_one_agent.output_validator
async def check_round_one(output: RoundOneEvaluation) -> RoundOneEvaluation:
    """Round 1 numbers 1..n across chapters (expediente-anatomy.md) and has no insufficient answers."""
    numbers = [observation.number for observation in output.observations]
    if numbers != list(range(1, len(numbers) + 1)):
        raise ModelRetry(f"Numera las observaciones de 1 a n, consecutivas y sin saltos; recibí {numbers}.")
    if any(o.category is ObservationCategory.INSUFFICIENT_ANSWER for o in output.observations):
        raise ModelRetry("La categoría respuesta_insuficiente es solo de la ronda 2; usa otra categoría.")
    return output


@round_two_agent.output_validator
async def check_round_two(ctx: RunContext[SeiaEvaluatorDeps], output: RoundTwoEvaluation) -> RoundTwoEvaluation:
    """A follow-up points to a round-1 number from the request; a new observation points to none."""
    if isinstance(output, VerdictProposal):
        return output
    known = ctx.deps.previous_observation_numbers
    for observation in output.observations:
        if observation.follow_up is FollowUpKind.NEW and observation.parent_number is not None:
            raise ModelRetry(f"La observación {observation.number} es nueva: omite parent_number.")
        if observation.follow_up is not FollowUpKind.NEW and observation.parent_number not in known:
            raise ModelRetry(
                f"La observación {observation.number} debe indicar en parent_number un número del ICSARA "
                f"recibido ({sorted(known)}); recibí {observation.parent_number}."
            )
    return output


def _deps(
    project: ProjectProfile,
    phase: SeiaPhase,
    *,
    similar_projects: SimilarProjectsFinder,
    context_packs: tuple[ContextPack, ...],
    excluded_expedientes: frozenset[str],
    previous_observation_numbers: frozenset[int] = frozenset(),
) -> SeiaEvaluatorDeps:
    # The expediente under evaluation is always denied, so no pack or precedent can leak its answer.
    own = frozenset({project.expediente_id}) if project.expediente_id else frozenset()
    excluded = excluded_expedientes | own
    return SeiaEvaluatorDeps(
        context_packs=context_packs,
        selector=ContextPackSelector.for_project(project, phase, excluded),
        similar_projects=similar_projects,
        excluded_expedientes=excluded,
        filed_before=project.filed_on,
        previous_observation_numbers=previous_observation_numbers,
    )


def _model(settings: ModelEndpointSettings, limits: SeiaEvaluatorSettings, http_client: httpx2.AsyncClient) -> Model:
    """The endpoint's model with the evaluator's attempt timeout and transport retries."""
    tuned = settings.model_copy(
        update={"timeout_seconds": limits.request_timeout_seconds, "max_retries": limits.transport_max_retries}
    )
    return responses_model(tuned, http_client)


def _usage_limits(limits: SeiaEvaluatorSettings, *, request_limit: int, tool_calls_limit: int | None) -> UsageLimits:
    return UsageLimits(
        request_limit=request_limit,
        tool_calls_limit=tool_calls_limit,
        total_tokens_limit=limits.max_total_tokens,
        per_request_input_tokens_limit=limits.max_request_input_tokens,
    )


async def evaluate_round_one(
    request: RoundOneRequest,
    settings: ModelEndpointSettings,
    http_client: httpx2.AsyncClient,
    *,
    limits: SeiaEvaluatorSettings | None = None,
    input_variant: InputVariant = InputVariant.FULL,
    options: RoundOneOptions | None = None,
    record: RunRecord | None = None,
    context_packs: tuple[ContextPack, ...] = CONTEXT_PACKS,
    excluded_expedientes: frozenset[str] = frozenset(),
) -> RoundOneEvaluation:
    """The summarised ICSARA the SEA would issue on the Titular's first filing.

    ``input_variant`` ``dedupe`` removes repeated text from the filing first (``filing_dedupe``).
    ``options`` turns on the checks, consensus and verification (``round_one_pipeline``); every
    call shares one usage, the token cap and the run deadline, and the request limit is one
    request plus the output retries per call.
    ``record``, when given, receives the usage, each request and the input size, even if the run fails.
    ``limits`` defaults to ``get_seia_evaluator_settings()``.

    Raises ``UsageLimitExceeded`` past the token cap or the request limit (one request plus the
    output retries), ``TimeoutError`` past the run deadline, and ``UnexpectedModelBehavior`` when the
    output stays invalid after ``settings.output_retries`` retries. None of them is retried.
    """
    limits = limits or get_seia_evaluator_settings()
    options = options or RoundOneOptions()
    record = record if record is not None else RunRecord()
    prepared, record.input_before, record.input_after, record.dedupe_removed = prepare_round_one_request(
        request, input_variant
    )
    deps = _deps(
        prepared.project,
        SeiaPhase.P2A_ICSARA_ROUND_ONE,
        similar_projects=placeholder_similar_projects,
        context_packs=context_packs,
        excluded_expedientes=excluded_expedientes,
    )
    evidence = check_evidence(prepared, options, record)
    prompt = (
        "Presentación inicial del Titular (ronda 1). Evalúala y entrega el ICSARA resumido con "
        f"`{ROUND_ONE_OUTPUT_TOOL}`.\n\n{prepared.model_dump_json(indent=2)}\n\n"
        + (f"{evidence}\n\n" if evidence else "")
        + ROUND_ONE_CLOSING_REMINDER
    )
    model = _model(settings, limits, http_client)
    retries = AgentRetries(output=settings.output_retries)
    usage_limits = _usage_limits(
        limits, request_limit=options.calls * (1 + settings.output_retries), tool_calls_limit=None
    )

    def evaluate(call: str) -> Awaitable[RoundOneEvaluation]:
        return run_recorded(
            round_one_agent,
            prompt,
            record,
            model=model,
            deps=deps,
            retries=retries,
            usage_limits=usage_limits,
            call=call,
        )

    def verify(verification_prompt: str) -> Awaitable[VerificationReport]:
        return run_recorded(
            verifier_agent,
            verification_prompt,
            record,
            model=model,
            deps=deps,
            retries=retries,
            usage_limits=usage_limits,
            call="verify",
        )

    async with asyncio.timeout(limits.run_timeout_seconds):
        return await run_round_one_calls(prepared, options, record, evaluate, verify)


async def evaluate_round_two(
    request: RoundTwoRequest,
    settings: ModelEndpointSettings,
    http_client: httpx2.AsyncClient,
    *,
    limits: SeiaEvaluatorSettings | None = None,
    record: RunRecord | None = None,
    similar_projects: SimilarProjectsFinder = placeholder_similar_projects,
    context_packs: tuple[ContextPack, ...] = CONTEXT_PACKS,
    excluded_expedientes: frozenset[str] = frozenset(),
) -> RoundTwoEvaluation:
    """The SEA's review of an Adenda: a summarised ICSARA complementario, or a verdict proposal for the ICE.

    Raises as ``evaluate_round_one`` does; ``UsageLimitExceeded`` also when the model calls tools too often.
    """
    limits = limits or get_seia_evaluator_settings()
    deps = _deps(
        request.project,
        SeiaPhase.P2B_ADENDA_REVIEW,
        similar_projects=similar_projects,
        context_packs=context_packs,
        excluded_expedientes=excluded_expedientes,
        previous_observation_numbers=frozenset(o.number for o in request.icsara),
    )
    prompt = (
        "ICSARA de la ronda 1 y Adenda del Titular (ronda 2). Revísala y entrega un ICSARA complementario "
        f"con `{COMPLEMENTARY_ICSARA_OUTPUT_TOOL}` o una propuesta de veredicto con `{VERDICT_OUTPUT_TOOL}`."
        f"\n\n{request.model_dump_json(indent=2)}"
    )
    async with asyncio.timeout(limits.run_timeout_seconds):
        return await run_recorded(
            round_two_agent,
            prompt,
            record if record is not None else RunRecord(),
            model=_model(settings, limits, http_client),
            deps=deps,
            retries=AgentRetries(output=settings.output_retries),
            usage_limits=_usage_limits(
                limits, request_limit=ROUND_TWO_REQUEST_LIMIT, tool_calls_limit=ROUND_TWO_TOOL_CALLS_LIMIT
            ),
        )
