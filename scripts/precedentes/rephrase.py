"""Rewrite each finding's ``advice`` in the committed fixture as an evaluator's observation, not a question (HIF-246).

One call per theme through the repo's model layer (Velum inkling-2-mini by default; ``--openai`` for
gpt-6-luna), with structured output ``{id, advice}``. A theme whose answer does not return every id
exactly once, or returns text that breaks the style rules, keeps its original advice. Only ``advice``
changes; ids, themes, statuses, locations, precedents, weights, reveal pairs and measures stay.
Run from the main checkout, like ``run_findings``: ``python -m scripts.precedentes.rephrase``.
"""

import asyncio
import json
import sys
from collections import Counter
from typing import Any

from pydantic import BaseModel

from platform_api.services.llm import model_agent, model_http_client
from platform_api.settings import ModelEndpointSettings, get_openai_settings, get_velum_settings
from scripts.precedentes.common import FIXTURE, read_json, scratch, write_json

MAX_CHARS = 280


class Rewrite(BaseModel):
    id: str
    advice: str


class Rewrites(BaseModel):
    rewrites: list[Rewrite]


INSTRUCTIONS = """\
Reescribe cada hallazgo como una observación de un evaluador del SEA sobre la DIA de un centro de datos.
Recibes por hallazgo: id, status, where (dónde está en la DIA) y la pregunta original (advice). Devuelve
para cada id exactamente una observación nueva, en español de Chile con tuteo ("incorpora", "indica",
"acredita", "complementa"), nunca voseo. Sin signos de interrogación. Una o dos oraciones, máximo 280
caracteres. Sin nombres de otros proyectos o titulares, sin números de resolución ni de expediente.
No agregues contenidos que la pregunta original no tenga.
Forma según status:
- no_encontrado: "La DIA no {aborda X}. {Incorpora/Indica/Acredita} {lo concreto}."
  Ejemplo: "La DIA no describe el desmantelamiento de los estanques de combustible ni la gestión de suelos
  contaminados en la fase de cierre. Incorpora estas medidas y cómo protegerás el recurso hídrico subterráneo."
- parcial: "La DIA aborda {X} ({where}), pero no {Y}. Complementa con {Z}."
- cubierto: "La DIA {indica/describe} {X} en {where}." Es una confirmación, sin instrucción."""


def _ok(text: str) -> bool:
    return bool(text.strip()) and "?" not in text and "¿" not in text and len(text) <= MAX_CHARS


async def _rewrite(settings: ModelEndpointSettings, client: Any, batch: list[dict[str, Any]]) -> dict[str, str]:
    # Only the first place the finding cites, so the observation stays within MAX_CHARS.
    items = [
        {"id": f["id"], "status": f["status"], "where": (f["where"] or "").split(";")[0] or None, "advice": f["advice"]}
        for f in batch
    ]
    result = await model_agent(settings, client, Rewrites, INSTRUCTIONS).run(json.dumps(items, ensure_ascii=False))
    counts = Counter(r.id for r in result.output.rewrites)
    wanted = {f["id"] for f in batch}
    if set(counts) != wanted or any(n != 1 for n in counts.values()):
        print(f"theme {batch[0]['theme']}: ids do not match, kept originals")
        return {}
    return {r.id: r.advice.strip() for r in result.output.rewrites if _ok(r.advice)}


async def run() -> dict[str, Any]:
    fixture: dict[str, Any] = read_json(FIXTURE)
    settings: ModelEndpointSettings = get_openai_settings() if "--openai" in sys.argv else get_velum_settings()
    themes: dict[str, list[dict[str, Any]]] = {}
    # Only findings still phrased as a question, so a second run retries just the ones kept.
    for finding in (f for f in fixture["findings"] if not _ok(f["advice"])):
        themes.setdefault(finding["theme"], []).append(finding)
    async with model_http_client() as client:
        results = await asyncio.gather(*(_rewrite(settings, client, batch) for batch in themes.values()))
    new = {k: v for result in results for k, v in result.items()}
    before = {f["id"]: f["advice"] for batch in themes.values() for f in batch}
    for finding in fixture["findings"]:
        finding["advice"] = new.get(finding["id"], finding["advice"])
    write_json(scratch(f"rephrase_raw_{len(before)}.json"), {"model": settings.model, "before": before, "after": new})
    print(f"{settings.model}: rewrote {len(new)} of {len(before)} findings")
    return fixture


def main() -> None:
    write_json(FIXTURE, asyncio.run(run()))


if __name__ == "__main__":
    main()
