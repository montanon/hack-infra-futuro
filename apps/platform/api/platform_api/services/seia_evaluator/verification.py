"""Verification pass over round-1 observations (switch ``--verify``, HIF-147).

First a deterministic check of each ``filing_reference``: the locators it names (pages, tables,
figures, annexes, numbered sections) are looked up in the filing. An observation whose locators
all fail is dropped here, without a model call. Every other observation goes to one model call
(``verifier_agent``, output tool ``entregar_verificacion``) with the filing; it returns one verdict
per observation, and the unsupported ones are dropped. An observation the model gave no verdict
is kept. The survivors are numbered 1..n again.
"""

import re
from collections.abc import Awaitable, Callable
from dataclasses import dataclass

from pydantic_ai import Agent, ToolOutput

from platform_api.services.seia_evaluator.agent_definition import AGENT_DEFINITION
from platform_api.services.seia_evaluator.evaluation_contracts import (
    Observation,
    ObservationVerdict,
    RoundOneEvaluation,
    RoundOneRequest,
    VerificationReport,
)
from platform_api.services.seia_evaluator.filing_dedupe import PAGE_MARKER
from platform_api.services.seia_evaluator.mandatory_checks import normalize
from platform_api.services.seia_evaluator.seia_evaluator_tools import SeiaEvaluatorDeps

VERIFICATION_OUTPUT_TOOL = "entregar_verificacion"
# "N° 3" ("Nº" normalizes to "no"); an id is a number ("3", "1-5", "4.2a"), a letter ("a", "b.1") or a roman numeral.
_NUMBER_SIGN = r"(?:n(?:°|o\b\.?|\.)\s*)?"
_ID = _NUMBER_SIGN + r"(\d[a-z0-9]*(?:[.\-][a-z0-9]+)*|[ivx]{1,4}\b|[a-z](?:[.\-]?\d+)*\b)"
_LOCATORS = {
    "página": re.compile(r"\b(?:p|pp|pag|pagina)\.?\s*(\d+)\b"),
    "tabla": re.compile(r"\btabla\s+" + _ID),
    "figura": re.compile(r"\bfigura\s+" + _ID),
    "anexo": re.compile(r"\banexo\s+" + _ID),
    "sección": re.compile(r"(?<![\w.])(\d+(?:\.\d+){1,4})(?![\w.]*\d)"),
}

verifier_agent: Agent[SeiaEvaluatorDeps, VerificationReport] = Agent(
    None,
    deps_type=SeiaEvaluatorDeps,
    output_type=ToolOutput(VerificationReport, name=VERIFICATION_OUTPUT_TOOL),
    instructions=AGENT_DEFINITION,
    defer_model_check=True,
    name="seia_evaluator_verification",
)

# The model call: a prompt in, the report out. The agent module binds it to the run's model and record.
VerifyCall = Callable[[str], Awaitable[VerificationReport]]


@dataclass(frozen=True)
class DroppedObservation:
    observation: Observation
    stage: str  # "reference" (deterministic) or "model"
    reason: str


@dataclass(frozen=True)
class VerificationStats:
    """Kept and dropped counts, for the run metadata (no observation text)."""

    observations_in: int
    dropped_by_reference: int
    sent_to_model: int
    dropped_by_model: int
    without_verdict: int
    kept: int


@dataclass(frozen=True)
class ReferenceCheck:
    found: tuple[str, ...]
    missing: tuple[str, ...]

    @property
    def all_missing(self) -> bool:
        return bool(self.missing) and not self.found


@dataclass(frozen=True)
class FilingIndex:
    """The filing's page numbers and its text, normalized, for locator lookups."""

    pages: frozenset[int]
    text: str

    @classmethod
    def of(cls, request: RoundOneRequest) -> "FilingIndex":
        pages = {
            int(marker.group(1))
            for section in request.filing
            for line in section.text.split("\n")
            if (marker := PAGE_MARKER.match(line))
        }
        text = "\n".join(normalize(f"{section.chapter}\n{section.text}") for section in request.filing)
        return cls(frozenset(pages), text)

    def has(self, kind: str, locator: str) -> bool:
        if kind == "página":
            return int(locator) in self.pages
        if kind == "sección":
            return re.search(rf"(?<![\w.]){re.escape(locator)}(?![\w]|\.\d)", self.text) is not None
        return re.search(rf"\b{kind}\s+{_NUMBER_SIGN}{re.escape(locator)}\b", self.text) is not None


def check_reference(reference: str | None, index: FilingIndex) -> ReferenceCheck:
    """Which locators of ``reference`` exist in the filing and which do not; none named, both empty."""
    found: list[str] = []
    missing: list[str] = []
    key = normalize(reference or "")
    for kind, pattern in _LOCATORS.items():
        for match in pattern.finditer(key):
            locator = match.group(1).rstrip(".-")
            label = f"{kind} {locator}"
            (found if index.has(kind, locator) else missing).append(label)
    return ReferenceCheck(tuple(dict.fromkeys(found)), tuple(dict.fromkeys(missing)))


def verification_prompt(request: RoundOneRequest, observations: list[Observation], notes: list[str]) -> str:
    listed = "\n".join(o.model_dump_json() for o in observations)
    noted = ("\n\nLocalizadores que un programa no encontró en la presentación:\n" + "\n".join(notes)) if notes else ""
    return (
        "Tarea de verificación (ronda 1, sección 4 de la definición). Abajo van la presentación del Titular y "
        "las observaciones de un ICSARA propuesto. Entrega un veredicto por cada número con "
        f"`{VERIFICATION_OUTPUT_TOOL}`.\n\n{request.model_dump_json(indent=2)}\n\n"
        f"Observaciones a verificar (una por línea):\n{listed}{noted}"
    )


async def verify_evaluation(
    evaluation: RoundOneEvaluation, request: RoundOneRequest, verify: VerifyCall
) -> tuple[RoundOneEvaluation, VerificationStats, list[DroppedObservation]]:
    """``evaluation`` without the observations whose reference or claim the filing does not support."""
    index = FilingIndex.of(request)
    dropped: list[DroppedObservation] = []
    sent: list[Observation] = []
    notes: list[str] = []
    for observation in evaluation.observations:
        check = check_reference(observation.filing_reference, index)
        if check.all_missing:
            reason = "la referencia cita lo que no existe en la presentación: " + ", ".join(check.missing)
            dropped.append(DroppedObservation(observation, "reference", reason))
            continue
        sent.append(observation)
        if check.missing:
            notes.append(f"Observación {observation.number}: {', '.join(check.missing)}.")
    verdicts: dict[int, ObservationVerdict] = {}
    if sent:
        report = await verify(verification_prompt(request, sent, notes))
        verdicts = {verdict.number: verdict for verdict in report.verdicts}
    kept: list[Observation] = []
    for observation in sent:
        verdict = verdicts.get(observation.number)
        if verdict is not None and not verdict.supported:
            dropped.append(DroppedObservation(observation, "model", verdict.reason))
        else:
            kept.append(observation.model_copy(update={"number": len(kept) + 1}))
    by_reference = sum(d.stage == "reference" for d in dropped)
    stats = VerificationStats(
        observations_in=len(evaluation.observations),
        dropped_by_reference=by_reference,
        sent_to_model=len(sent),
        dropped_by_model=len(dropped) - by_reference,
        without_verdict=sum(o.number not in verdicts for o in sent),
        kept=len(kept),
    )
    return evaluation.model_copy(update={"observations": kept}), stats, dropped
