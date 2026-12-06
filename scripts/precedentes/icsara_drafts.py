"""Draft, for each open finding, the observation an SEA evaluator would write in ST5's ICSARA (HIF-257).

One call over the ``parcial`` and ``no_encontrado`` findings of the committed fixture, through the
repo's model layer (gpt-6-luna by default; ``--velum`` for inkling-2-mini). Each draft is grounded
only in the finding's advice, location and precedent quote. A draft that breaks the rules (a
question, too long, a precedent name, a resolution number) is asked for once more; if it still
fails, that finding stays without one. Only ``findings[].icsara_draft`` changes.
Run from the main checkout, like ``run_findings``: ``python -m scripts.precedentes.icsara_drafts``.
"""

import asyncio
import json
import re
import sys
import time
from typing import Any

from pydantic import BaseModel

from platform_api.services.llm import model_agent, model_http_client
from platform_api.settings import ModelEndpointSettings, get_openai_settings, get_velum_settings
from scripts.precedentes.common import FIXTURE, read_json, scratch, write_json

MAX_CHARS = 320
# Resolution and document numbers ("Ord. N° 123", "Res. Ex. 45", "N°31"), which a draft must not carry.
NUMBERED_ACT = re.compile(r"\b(?:Ord|Res|Resoluci[oó]n|Oficio)\b\.?|N[°º]\s?\d", re.IGNORECASE)


class Draft(BaseModel):
    id: str
    icsara_draft: str


class Drafts(BaseModel):
    drafts: list[Draft]


INSTRUCTIONS = """\
Eres evaluador del SEA y redactas observaciones del ICSARA para la DIA de un centro de datos. Recibes,
por hallazgo: id, status (parcial o no_encontrado), where (dónde trata el tema la DIA), la observación
del revisor (advice) y lo que el SEA pidió antes a un proyecto comparable (precedent_quote).
Para cada id escribe exactamente una observación con la voz formal del SEA ("Se solicita al titular …",
"El titular deberá …"), una o dos oraciones, máximo 320 caracteres, afirmativa, sin signos de
interrogación. Debe referirse a ESTE proyecto: cita el capítulo o numeral de la DIA de "where" cuando
exista. No nombres el proyecto comparable, su titular ni comunas, no cites números de oficios,
resoluciones ni decretos con "N°", ni datos personales. Usa solo lo que dicen advice, where y
precedent_quote; no inventes cifras ni antecedentes."""


def _ok(text: str, banned: set[str]) -> bool:
    lowered = text.lower()
    return (
        bool(text.strip())
        and "?" not in text
        and "¿" not in text
        and len(text) <= MAX_CHARS
        and not NUMBERED_ACT.search(text)
        and not any(word in lowered for word in banned)
    )


def _banned(fixture: dict[str, Any]) -> set[str]:
    """Names that must not appear in a draft: the comparable projects and their comunas."""
    words = set()
    for precedent in fixture["precedents"]:
        words.add(precedent["name"].lower())
        words.add(precedent["comuna"].lower())
    return words


def _items(findings: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return [
        {
            "id": f["id"],
            "status": f["status"],
            "where": f["where"],
            "advice": f["advice"],
            "precedent_quote": f["precedent"]["quote"],
        }
        for f in findings
    ]


async def _call(settings: ModelEndpointSettings, client: Any, findings: list[dict[str, Any]]) -> list[Draft]:
    agent = model_agent(settings, client, Drafts, INSTRUCTIONS)
    result = await agent.run(json.dumps(_items(findings), ensure_ascii=False))
    return result.output.drafts


async def run() -> tuple[dict[str, Any], dict[str, Any]]:
    fixture: dict[str, Any] = read_json(FIXTURE)
    settings: ModelEndpointSettings = get_velum_settings() if "--velum" in sys.argv else get_openai_settings()
    banned = _banned(fixture)
    open_findings = [f for f in fixture["findings"] if f["status"] != "cubierto"]
    accepted: dict[str, str] = {}
    attempts = []
    started = time.monotonic()
    async with model_http_client() as client:
        todo = open_findings
        for _ in range(2):  # the call, and one retry for the drafts that failed
            if not todo:
                break
            drafts = await _call(settings, client, todo)
            wanted = {f["id"] for f in todo}
            seen: set[str] = set()
            for draft in drafts:
                if draft.id in wanted and draft.id not in seen and _ok(draft.icsara_draft, banned):
                    accepted[draft.id] = draft.icsara_draft.strip()
                seen.add(draft.id)
            attempts.append({"asked": len(todo), "returned": len(drafts), "accepted_total": len(accepted)})
            todo = [f for f in todo if f["id"] not in accepted]
    duration = round(time.monotonic() - started, 1)
    for finding in fixture["findings"]:
        if finding["id"] in accepted:
            finding["icsara_draft"] = accepted[finding["id"]]
    raw = {
        "model": settings.model,
        "duration_s": duration,
        "attempts": attempts,
        "dropped": [f["id"] for f in open_findings if f["id"] not in accepted],
        "drafts": accepted,
    }
    return fixture, raw


def main() -> None:
    fixture, raw = asyncio.run(run())
    write_json(FIXTURE, fixture)
    write_json(scratch("icsara_drafts_raw.json"), raw)
    print({k: v for k, v in raw.items() if k != "drafts"})


if __name__ == "__main__":
    main()
