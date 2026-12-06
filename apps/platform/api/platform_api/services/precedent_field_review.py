"""Live review of one DIA chapter field against what the SEA asked a comparable project (HIF-246).

The precedent is Data Center SCL02-SCL03 (expediente 2155167505), the only data-center project in
the RM filed before ST5 with a mined first ICSARA. Its round-1 rows for the field's theme go to the
configured model (``PLATFORM_LLM_PROVIDER``) with the titular's text; the model says, per relevant
row, whether the text covers it, where, and what to check. A theme with no rows calls no model.
Rows that fill the SEA's Ficha resumen form, or may name a person, are dropped, as in
``scripts/precedentes/funnel.py`` (the offline run used the same rules).
"""

import asyncio
import json
import re
from dataclasses import dataclass
from functools import cache
from typing import Literal

import httpx2
from pydantic import BaseModel, Field
from pydantic_ai.exceptions import ModelRequestTimeout

from hif_similares.expediente import DATA_DIR
from hif_similares.themes import Theme
from platform_api.services.llm import model_agent
from platform_api.settings import get_model_endpoint_settings

PRECEDENT_EXPEDIENTE = "2155167505"
PRECEDENT_PROJECT = "Data Center SCL02-SCL03"
MAX_FINDINGS = 6
TIMEOUT_SECONDS = 25.0

CoverageStatus = Literal["cubierto", "parcial", "no_encontrado"]
# What the titular should look at first.
STATUS_ORDER: dict[CoverageStatus, int] = {"no_encontrado": 0, "parcial": 1, "cubierto": 2}

FORM_PLACEHOLDER = re.compile(r"\[[^\]]{3,}\]")
REQUEST_VERB = re.compile(r"solicita|deber[áa]|aclar|present|rectific|ampli|incorpor", re.IGNORECASE)
PERSON_MARKER = re.compile(r"\b(?:Sr|Sra|Srta|Don|Doña)\.?\s+[A-ZÁÉÍÓÚ]", re.UNICODE)


@dataclass(frozen=True)
class PrecedentRow:
    id: str
    theme: Theme
    summary: str


@dataclass(frozen=True)
class FieldFinding:
    id: str
    theme: Theme
    status: CoverageStatus
    advice: str
    where: str | None
    expediente: str
    project: str
    problem_id: str
    quote: str
    weight: int


@dataclass(frozen=True)
class FieldReview:
    findings: list[FieldFinding]
    # None when no model was called (the theme has no precedent rows).
    model: str | None


def _usable(theme: str, summary: str) -> bool:
    form_section = theme == Theme.FICHA_RESUMEN and not REQUEST_VERB.search(summary)
    if FORM_PLACEHOLDER.search(summary) or "REPRESENTANTE LEGAL" in summary.upper() or form_section:
        return False
    return not PERSON_MARKER.search(summary)


@cache
def precedent_rows() -> tuple[PrecedentRow, ...]:
    """The precedent's usable round-1 rows, from the committed problems artifact."""
    raw = json.loads((DATA_DIR / "problems" / f"{PRECEDENT_EXPEDIENTE}.json").read_text(encoding="utf-8"))
    return tuple(
        PrecedentRow(id=str(p["id"]), theme=Theme(p["theme"]), summary=str(p["summary"]))
        for p in raw["problems"]
        if p["round"] == 1 and _usable(p["theme"], str(p["summary"]))
    )


def rows_for(theme: Theme) -> list[PrecedentRow]:
    return [row for row in precedent_rows() if row.theme == theme]


class _ModelFinding(BaseModel):
    problem_id: str = Field(description="Id de la observación del precedente.")
    status: CoverageStatus
    where: str | None = Field(
        description="Cita breve y literal del texto del titular donde lo trata; null si no_encontrado."
    )
    advice: str = Field(min_length=1, description="Observación generalizada (no una pregunta), con tuteo chileno.")


class _ModelReview(BaseModel):
    findings: list[_ModelFinding] = Field(max_length=12)


INSTRUCTIONS = """\
Eres un revisor experto del SEIA (Chile). Recibes las observaciones que el SEA hizo en el PRIMER ICSARA
a un proyecto comparable (un centro de datos en la Región Metropolitana), cada una con su id, y el texto
que un titular escribió para el mismo capítulo de su DIA.

Elige a lo más 6 observaciones del precedente que sean relevantes para un centro de datos cualquiera
(omite las que solo tienen sentido para el precedente: su historia, visitas a sus instalaciones, otros
proyectos suyos). Para cada una:
- status: "cubierto" si el texto entrega lo pedido de forma concreta; "parcial" si lo trata pero falta
  algo concreto; "no_encontrado" si el texto no lo trata.
- where: una cita breve y literal (máximo 120 caracteres) del texto del titular donde lo trata; null si
  es no_encontrado. No inventes citas.
- advice: una observación breve (una o dos oraciones, máximo 280 caracteres), nunca una pregunta ni
  con signos "¿?", en español de Chile con tuteo, nunca voseo. Si es no_encontrado: "El texto no
  {aborda X}. {Incorpora/Indica/Acredita} {lo concreto}."; si es parcial: "El texto aborda {X}, pero
  no {Y}. Complementa con {Z}."; si es cubierto: "El texto {indica/describe} {X}." Sin nombres del precedente ni de su titular, sin comunas,
  números de resolución, expedientes ni fechas del precedente. Sin afirmar que el SEA siempre lo exige.

Juzga solo con el texto que recibes. Responde solo con la estructura pedida."""


def _prompt(rows: list[PrecedentRow], text: str) -> str:
    observations = json.dumps([{"id": r.id, "summary": r.summary} for r in rows], ensure_ascii=False)
    return f"# Observaciones del precedente\n{observations}\n\n# Texto del titular\n{text}"


def _normalise(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip().casefold()


def _findings(theme: Theme, rows: list[PrecedentRow], text: str, review: _ModelReview) -> list[FieldFinding]:
    by_id = {row.id: row for row in rows}
    weight = len(rows)
    said = _normalise(text)
    seen: set[str] = set()
    findings: list[FieldFinding] = []
    for found in review.findings:
        row = by_id.get(found.problem_id)
        if row is None or row.id in seen:
            continue  # an id the model invented, or repeated
        seen.add(row.id)
        # Keep a location only if it quotes the titular's text; a made-up quote is worse than none.
        where = found.where if found.where and _normalise(found.where) in said else None
        findings.append(
            FieldFinding(
                id=f"live-{row.id}",
                theme=theme,
                status=found.status,
                advice=found.advice.strip(),
                where=where,
                expediente=PRECEDENT_EXPEDIENTE,
                project=PRECEDENT_PROJECT,
                problem_id=row.id,
                quote=row.summary,
                weight=weight,
            )
        )
    return sorted(findings, key=lambda f: STATUS_ORDER[f.status])[:MAX_FINDINGS]


async def review_field(theme: Theme, text: str, http_client: httpx2.AsyncClient) -> FieldReview:
    """Review ``text`` against the precedent's rows for ``theme``.

    Raises ``LLMNotConfiguredError`` without a key, the model layer's errors when the model fails, and
    ``ModelRequestTimeout`` after ``TIMEOUT_SECONDS``; the API maps them to 502/503.
    """
    rows = rows_for(theme)
    if not rows:
        return FieldReview(findings=[], model=None)
    settings = get_model_endpoint_settings()
    agent = model_agent(settings, http_client, _ModelReview, INSTRUCTIONS)
    try:
        async with asyncio.timeout(TIMEOUT_SECONDS):
            result = await agent.run(_prompt(rows, text))
    except TimeoutError as exc:
        raise ModelRequestTimeout(settings.model, TIMEOUT_SECONDS) from exc
    return FieldReview(findings=_findings(theme, rows, text, result.output), model=settings.model)
