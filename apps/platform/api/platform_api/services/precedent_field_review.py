"""Live review of one DIA chapter field against what the SEA asked a comparable project (HIF-246, HIF-261).

When the caller gives project metadata (at least ``tipologia``), the precedent is chosen by
similarity via ``hif_similares.matching`` from the SEIA expedientes in the database that have usable
round-1 observations for the chapter's theme. Without project metadata, the default precedent
(Data Center SCL02-SCL03, expediente 2155167505) is used for backward compatibility.

Its round-1 rows for the field's theme go to the configured model (``PLATFORM_LLM_PROVIDER``) with
the titular's text; the model says, per relevant row, whether the text covers it, where, and what
to check. When no comparable precedent has rows for the theme, no model is called and the review
says so (``reason="sin_precedentes"``); when rows exist but the model returns nothing usable,
``NoUsableFindingsError`` is raised rather than an empty review, which would read as "nothing to
check". Rows that fill the SEA's Ficha resumen form, or may name a person, are dropped, as in
``scripts/precedentes/funnel.py`` (the offline run used the same rules).
"""

import asyncio
import json
import math
import re
from dataclasses import dataclass
from functools import cache
from typing import Literal

import httpx2
from pydantic import BaseModel, Field
from pydantic_ai.exceptions import ModelRequestTimeout
from sqlalchemy import select
from sqlalchemy.orm import Session
from sqlmodel import col

from hif_db.models import Expediente
from hif_similares.expediente import DATA_DIR
from hif_similares.matching import Subject, coordinates, distance_km, score_candidate, subject_from_query
from hif_similares.themes import Theme
from platform_api.services.llm import model_agent
from platform_api.settings import get_model_endpoint_settings

PRECEDENT_EXPEDIENTE = "2155167505"
PRECEDENT_PROJECT = "Data Center SCL02-SCL03"
# Where the default precedent sits (apps/platform/web/src/features/precedents/fixture.json).
PRECEDENT_COMUNAS = ("Colina",)
MAX_FINDINGS = 6
MAX_ADVICE_CHARS = 280
TIMEOUT_SECONDS = 25.0

CoverageStatus = Literal["cubierto", "parcial", "no_encontrado"]
# What the titular should look at first.
STATUS_ORDER: dict[CoverageStatus, int] = {"no_encontrado": 0, "parcial": 1, "cubierto": 2}

FORM_PLACEHOLDER = re.compile(r"\[[^\]]{3,}\]")
REQUEST_VERB = re.compile(r"solicita|deber[áa]|aclar|present|rectific|ampli|incorpor", re.IGNORECASE)
PERSON_MARKER = re.compile(r"\b(?:Sr|Sra|Srta|Don|Doña)\.?\s+[A-ZÁÉÍÓÚ]", re.UNICODE)
_PROJECT_CODE_TOKEN = re.compile(r"[A-Za-zÁÉÍÓÚÑáéíóúñ0-9]+")
_COMUNA_SEPARATOR = re.compile(r"[-,/;]+")
_MIN_CODE_TOKEN_LEN = 3

NoFindingsReason = Literal["sin_precedentes"]


class NoUsableFindingsError(Exception):
    """The theme has precedent rows, but the model's answer left no finding that follows the rules."""


@dataclass(frozen=True)
class ProjectContext:
    """Attributes of the submitted project used to choose a comparable precedent."""

    tipologia: str
    comuna: str | None = None
    region: str | None = None
    via: str | None = None
    lon: float | None = None
    lat: float | None = None
    exclude_expediente: str | None = None


@dataclass(frozen=True)
class Precedent:
    """The comparable SEIA expediente whose round-1 ICSARA rows ground the review."""

    expediente: str
    project: str
    comunas: tuple[str, ...] = ()
    tipologia: str | None = None
    region: str | None = None


DEFAULT_PRECEDENT = Precedent(
    expediente=PRECEDENT_EXPEDIENTE,
    project=PRECEDENT_PROJECT,
    comunas=PRECEDENT_COMUNAS,
    tipologia="ñ.3",
    region="RM",
)


def _identifier_terms(precedent: Precedent) -> list[str]:
    terms: list[str] = []
    project = precedent.project.strip()
    if project:
        terms.append(project)
        for token in _PROJECT_CODE_TOKEN.findall(project):
            if (
                len(token) >= _MIN_CODE_TOKEN_LEN
                and any(ch.isalpha() for ch in token)
                and any(ch.isdigit() for ch in token)
            ):
                terms.append(token)
    terms.extend(comuna for comuna in precedent.comunas if comuna)
    return terms


@cache
def _identifier_pattern(precedent: Precedent) -> re.Pattern[str]:
    # Advice that names the precedent leaks its file into a generic observation: its name (or its
    # code tokens), comuna, expediente, an oficio ("Ord.", "N°") or a resolution number ("207/2022").
    parts = [*(rf"\b{re.escape(term)}\b" for term in _identifier_terms(precedent))]
    if precedent.expediente:
        parts.append(re.escape(precedent.expediente))
    parts.extend((r"\bOrd\.", r"\bN\s*[°º]", r"\b\d{2,4}/\d{4}\b"))
    return re.compile("|".join(parts), re.IGNORECASE)


PRECEDENT_IDENTIFIER = _identifier_pattern(DEFAULT_PRECEDENT)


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
    # "sin_precedentes" when the theme has no precedent rows; None when the model reviewed the text.
    reason: NoFindingsReason | None


def _usable(theme: str, summary: str) -> bool:
    form_section = theme == Theme.FICHA_RESUMEN and not REQUEST_VERB.search(summary)
    if FORM_PLACEHOLDER.search(summary) or "REPRESENTANTE LEGAL" in summary.upper() or form_section:
        return False
    return not PERSON_MARKER.search(summary)


def _tipology_letter(code: str) -> str:
    return code.strip().casefold().split(".", maxsplit=1)[0]


def _split_comunas(comunas_text: str | None) -> tuple[str, ...]:
    if not comunas_text:
        return ()
    return tuple(part.strip() for part in _COMUNA_SEPARATOR.split(comunas_text) if part.strip())


def _available_problem_ids() -> tuple[str, ...]:
    """Expediente ids that have a mined problems artifact under ``DATA_DIR / 'problems'``."""
    problems_dir = DATA_DIR / "problems"
    if not problems_dir.is_dir():
        return ()
    return tuple(sorted(path.stem for path in problems_dir.glob("*.json") if path.stem.isdigit()))


@cache
def precedent_rows(expediente: str = PRECEDENT_EXPEDIENTE) -> tuple[PrecedentRow, ...]:
    """The precedent's usable round-1 rows, from the committed problems artifact."""
    path = DATA_DIR / "problems" / f"{expediente}.json"
    if not path.exists():
        return ()
    raw = json.loads(path.read_text(encoding="utf-8"))
    return tuple(
        PrecedentRow(id=str(p["id"]), theme=Theme(p["theme"]), summary=str(p["summary"]))
        for p in raw.get("problems", [])
        if p.get("round") == 1 and _usable(str(p["theme"]), str(p["summary"]))
    )


def rows_for(theme: Theme, expediente: str = PRECEDENT_EXPEDIENTE) -> list[PrecedentRow]:
    return [row for row in precedent_rows(expediente) if row.theme == theme]


def _subject_from_context(project: ProjectContext, tipologia: str) -> Subject:
    comuna = project.comuna.strip() if project.comuna and project.comuna.strip() else None
    region = project.region.strip() if project.region and project.region.strip() else None
    via = project.via.strip().upper() if project.via and project.via.strip() else None
    if project.lon is not None and project.lat is not None:
        return subject_from_query(
            lon=project.lon,
            lat=project.lat,
            letra_tipologia=tipologia,
            comuna=comuna,
            region=region,
            via=via,
        )
    return Subject(
        letra_tipologia=tipologia,
        via=via,
        comuna=comuna,
        region=region,
        estado=None,
        fecha_presentacion=None,
        inversion_us=None,
        lon=None,
        lat=None,
        id_expediente=None,
    )


def select_precedent(
    session: Session,
    project: ProjectContext,
    theme: Theme | None = None,
) -> Precedent | None:
    """Choose the most similar SEIA expediente with usable round-1 observations via ``hif_similares``.

    Only expedientes whose problems artifact has usable round-1 rows (for ``theme`` when given) and
    whose tipología shares at least the same art. 3 letter are eligible, mirroring
    ``hif_similares.matching``'s widest stage. Returns ``None`` when no comparable precedent exists.
    """
    tipologia = project.tipologia.strip().lower()
    if not tipologia:
        return None
    eligible_ids = [
        int(exp_id)
        for exp_id in _available_problem_ids()
        if exp_id != project.exclude_expediente
        and (bool(rows_for(theme, exp_id)) if theme is not None else bool(precedent_rows(exp_id)))
    ]
    if not eligible_ids:
        return None
    candidates = list(session.scalars(select(Expediente).where(col(Expediente.seia_id).in_(eligible_ids))).all())
    target_letter = _tipology_letter(tipologia)
    comparable = [
        candidate
        for candidate in candidates
        if candidate.typology_letter is not None and _tipology_letter(candidate.typology_letter) == target_letter
    ]
    if not comparable:
        return None
    subject = _subject_from_context(project, tipologia)

    def _rank_key(candidate: Expediente) -> tuple[int, float, str]:
        scored = score_candidate(subject, candidate)
        dist = math.inf
        if subject.lon is not None and subject.lat is not None:
            c_lon, c_lat = coordinates(candidate)
            if c_lon is not None and c_lat is not None:
                dist = distance_km(subject.lon, subject.lat, c_lon, c_lat)
        return (-scored.score, dist, scored.id_expediente)

    best = min(comparable, key=_rank_key)
    return Precedent(
        expediente=str(best.seia_id),
        project=best.name,
        comunas=_split_comunas(best.comunas_text),
        tipologia=best.typology_letter,
        region=best.region_label,
    )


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
a un proyecto comparable de tipología similar, cada una con su id, y el texto que un titular escribió
para el mismo capítulo de su DIA.

Elige a lo más 6 observaciones del precedente que sean relevantes para un proyecto comparable cualquiera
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


def _advice_ok(advice: str, precedent: Precedent = DEFAULT_PRECEDENT) -> bool:
    """An observation, short, that does not name the precedent (the rules INSTRUCTIONS gives)."""
    if "?" in advice or "¿" in advice or len(advice) > MAX_ADVICE_CHARS:
        return False
    return not _identifier_pattern(precedent).search(advice)


def _findings(
    theme: Theme,
    precedent: Precedent,
    rows: list[PrecedentRow],
    text: str,
    review: _ModelReview,
) -> list[FieldFinding]:
    by_id = {row.id: row for row in rows}
    weight = len(rows)
    said = _normalise(text)
    seen: set[str] = set()
    findings: list[FieldFinding] = []
    for found in review.findings:
        row = by_id.get(found.problem_id)
        advice = found.advice.strip()
        if row is None or row.id in seen or not _advice_ok(advice, precedent):
            continue  # an id the model invented or repeated, or advice that breaks the rules
        seen.add(row.id)
        # Keep a location only if it quotes the titular's text; a made-up quote is worse than none.
        where = found.where if found.where and _normalise(found.where) in said else None
        findings.append(
            FieldFinding(
                id=f"live-{row.id}",
                theme=theme,
                status=found.status,
                advice=advice,
                where=where,
                expediente=precedent.expediente,
                project=precedent.project,
                problem_id=row.id,
                quote=row.summary,
                weight=weight,
            )
        )
    return sorted(findings, key=lambda f: STATUS_ORDER[f.status])[:MAX_FINDINGS]


async def review_field(
    theme: Theme,
    text: str,
    http_client: httpx2.AsyncClient,
    *,
    session: Session | None = None,
    project: ProjectContext | None = None,
) -> FieldReview:
    """Review ``text`` against a comparable precedent's rows for ``theme``.

    Raises ``LLMNotConfiguredError`` without a key, the model layer's errors when the model fails, and
    ``ModelRequestTimeout`` after ``TIMEOUT_SECONDS``; the API maps them to 502/503. Raises
    ``NoUsableFindingsError`` when the theme has rows but no finding survives the checks (502).
    """
    if project is not None:
        if session is None:
            raise ValueError("session is required when project context is given")
        precedent = select_precedent(session, project, theme)
        if precedent is None:
            return FieldReview(findings=[], model=None, reason="sin_precedentes")
    else:
        precedent = DEFAULT_PRECEDENT
    rows = rows_for(theme, precedent.expediente)
    if not rows:
        return FieldReview(findings=[], model=None, reason="sin_precedentes")
    settings = get_model_endpoint_settings()
    agent = model_agent(settings, http_client, _ModelReview, INSTRUCTIONS)
    try:
        async with asyncio.timeout(TIMEOUT_SECONDS):
            result = await agent.run(_prompt(rows, text))
    except TimeoutError as exc:
        raise ModelRequestTimeout(settings.model, TIMEOUT_SECONDS) from exc
    findings = _findings(theme, precedent, rows, text, result.output)
    if not findings:
        raise NoUsableFindingsError(f"{settings.model} returned no usable finding for {theme.value}")
    return FieldReview(findings=findings, model=settings.model, reason=None)
