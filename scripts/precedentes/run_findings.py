"""The blind run: the model reads ST5's original DIA against what the SEA asked a comparable project (HIF-246).

Input: the precedent's usable round-1 rows (``funnel.json``) and ST5's DIA (``st5_filing.json``),
both from the scratch directory. One call through the repo's model layer (``platform_api.services.llm``)
with the OpenAI endpoint; the model never sees ST5's real ICSARA. Writes ``findings_raw.json``
(output, model, tokens, duration) to the scratch directory. Settings come from ``.env`` in the
current directory, so run it from the main checkout:
``uv run --project <worktree> python -m scripts.precedentes.run_findings``.
"""

import asyncio
import json
import sys
import time
from datetime import datetime
from typing import Any, Literal
from zoneinfo import ZoneInfo

from pydantic import BaseModel, Field

from platform_api.services.llm import model_agent, model_http_client
from platform_api.settings import ModelEndpointSettings, get_openai_settings, get_velum_settings
from scripts.precedentes.common import read_json, scratch, write_json

ThemeSlug = Literal[
    "descripcion_proyecto",
    "normativa",
    "pas",
    "art11",
    "contingencias",
    "ficha_resumen",
    "pladeco",
    "planes_regionales",
    "compatibilidad_territorial",
    "compromisos_voluntarios",
    "otras",
]


class Finding(BaseModel):
    problem_ids: list[str] = Field(min_length=1, description="Ids de las observaciones del precedente que agrupa.")
    theme: ThemeSlug = Field(description="Capítulo del ICSARA (tema) al que pertenece.")
    status: Literal["cubierto", "parcial", "no_encontrado"]
    where: str | None = Field(
        description="Dónde está en la DIA, como 'Cap. N, x.y' (capítulo y numeral de la DIA); null si no_encontrado."
    )
    advice: str = Field(
        min_length=1, description="Pregunta generalizada para cualquier centro de datos, con tuteo chileno."
    )


class Findings(BaseModel):
    findings: list[Finding]
    omitted_ids: list[str] = Field(
        default_factory=list, description="Ids que solo aplican al precedente y no se generalizan."
    )


INSTRUCTIONS = """\
Eres un revisor experto del SEIA (Chile). Recibes dos cosas:
1. Las observaciones que el SEA hizo en el PRIMER ICSARA a un proyecto comparable (un centro de datos
   en la Región Metropolitana), cada una con su id y su tema (capítulo del ICSARA).
2. La DIA original, tal como fue ingresada, de OTRO centro de datos (el proyecto en revisión).

Tu tarea: para cada observación del precedente, revisa si la DIA del proyecto en revisión ya entrega lo
que el SEA pidió al precedente. Puedes agrupar en un solo hallazgo las observaciones que piden lo mismo.
Cada id aparece en a lo más un hallazgo. Si una observación solo tiene sentido para el precedente (su
historia propia, una visita a sus instalaciones, otro proyecto suyo), ponla en omitted_ids.

Para cada hallazgo:
- status: "cubierto" si la DIA entrega lo pedido de forma concreta; "parcial" si lo trata pero falta algo
  concreto de lo pedido; "no_encontrado" si no lo encuentras en la DIA.
- where: el capítulo y numeral de la DIA donde lo encontraste, como "Cap. 1, 1.6.4" (o "Cap. 3" si no
  hay numeral); null cuando es no_encontrado. Cita solo numerales que estén en el texto.
- advice: una pregunta breve (una o dos oraciones) que cualquier titular de un centro de datos debería
  poder responder con su DIA, en español de Chile con tuteo ("tu proyecto", "¿indicas…?", "revisa"),
  nunca voseo. Sin nombres del precedente ni de su titular, sin comunas, números de resolución,
  expedientes ni fechas del precedente. Sin afirmar que el SEA siempre lo exige.
- theme: el tema de la(s) observación(es) del precedente.

Reglas: no uses ningún conocimiento previo sobre la evaluación real del proyecto en revisión, sus ICSARA,
Adendas ni su resolución; juzga solo con la DIA que recibes y las observaciones del precedente. No
inventes contenidos de la DIA. Responde solo con la estructura pedida."""


def _prompt(rows: list[dict[str, str]], filing: list[dict[str, str]]) -> str:
    parts = ["# Observaciones del primer ICSARA del proyecto comparable", json.dumps(rows, ensure_ascii=False)]
    parts.append("# DIA del proyecto en revisión")
    parts.extend(f"## {section['chapter']}\n{section['text']}" for section in filing)
    return "\n\n".join(parts)


# Per-theme mode (Velum): which DIA chapters each ICSARA theme of the precedent is checked against.
CHAPTERS_BY_THEME: dict[str, tuple[int, ...]] = {
    "descripcion_proyecto": (1, 2),
    "normativa": (6, 1),
    "pas": (6,),
    "art11": (3,),
    "contingencias": (2,),
    "ficha_resumen": (10,),
    "pladeco": (4,),
    "planes_regionales": (4, 5, 7),
    "compatibilidad_territorial": (4, 1),
    "compromisos_voluntarios": (7, 1),
    "otras": (1, 6),
}


def _chapter_number(section: dict[str, str]) -> int:
    return int(section["chapter"].split(".")[1].strip())


async def _call(settings: ModelEndpointSettings, client: Any, prompt: str) -> tuple[Findings, Any]:
    result = await model_agent(settings, client, Findings, INSTRUCTIONS).run(prompt)
    return result.output, result.usage


async def run(*, per_theme: bool) -> dict[str, object]:
    rows = read_json(scratch("funnel.json"))["rows"]
    filing = read_json(scratch("st5_filing.json"))
    settings: ModelEndpointSettings = get_velum_settings() if per_theme else get_openai_settings()
    started = time.monotonic()
    recorded_at = datetime.now(ZoneInfo("America/Santiago")).isoformat(timespec="seconds")
    async with model_http_client() as client:
        if per_theme:
            themes = sorted({row["theme"] for row in rows})
            prompts = []
            for theme in themes:
                wanted = CHAPTERS_BY_THEME[theme]
                sections = sorted(
                    (s for s in filing if _chapter_number(s) in wanted), key=lambda s: wanted.index(_chapter_number(s))
                )
                prompts.append(_prompt([r for r in rows if r["theme"] == theme], sections))
            results = await asyncio.gather(*(_call(settings, client, p) for p in prompts))
            outputs = [
                Findings(
                    findings=[f.model_copy(update={"theme": theme}) for f in out.findings], omitted_ids=out.omitted_ids
                )
                for theme, (out, _) in zip(themes, results, strict=True)
            ]
            usages = [usage for _, usage in results]
        else:
            out, usage = await _call(settings, client, _prompt(rows, filing))
            outputs, usages = [out], [usage]
    duration = time.monotonic() - started
    known = {row["id"] for row in rows}
    used: set[str] = set()
    valid: list[Finding] = []
    invalid: list[Finding] = []
    for output in outputs:
        for finding in output.findings:
            ids = [i for i in finding.problem_ids if i in known and i not in used]
            used.update(ids)
            (invalid if not ids else valid).append(
                finding.model_copy(update={"problem_ids": ids or finding.problem_ids})
            )
    return {
        "recorded_at": recorded_at,
        "model": settings.model,
        "mode": "per_theme" if per_theme else "whole_filing",
        "reasoning_effort": settings.reasoning_effort,
        "duration_s": round(duration, 1),
        "usage": {
            "input_tokens": sum(u.input_tokens for u in usages),
            "output_tokens": sum(u.output_tokens for u in usages),
            "requests": sum(u.requests for u in usages),
        },
        "findings": [f.model_dump() for f in valid],
        "invalid_findings": [f.model_dump() for f in invalid],
        "omitted_ids": [i for o in outputs for i in o.omitted_ids],
    }


def main() -> None:
    raw = asyncio.run(run(per_theme="--velum-per-theme" in sys.argv))
    path = scratch("findings_raw.json")
    write_json(path, raw)
    print(f"{raw['model']} {raw['duration_s']} s {raw['usage']}; {len(raw['findings'])} findings; {path}")  # type: ignore[arg-type]  # raw is a plain dict of JSON values


if __name__ == "__main__":
    main()
