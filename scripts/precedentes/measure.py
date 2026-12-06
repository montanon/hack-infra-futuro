"""Measure the blind run: which of ST5's real round-1 observations did the agent's warnings anticipate (HIF-246)?

A second model call, after the blind run, through the repo's model layer: given the agent's
warnings (findings ``parcial`` or ``no_encontrado``: advice and theme) and ST5's real first-ICSARA
observations (``st5_icsara1.json``), it lists the observations whose concrete ask some warning
already makes. Labels (``pre_filing_detectable``) come from the gold CSV afterwards; the model
does not see them. Writes ``measure_raw.json`` to the scratch directory.
Run from the main checkout, like ``run_findings``.
"""

import asyncio
import csv
import json
import sys
import time

from pydantic import BaseModel, Field

from platform_api.services.llm import model_agent, model_http_client
from platform_api.settings import ModelEndpointSettings, get_openai_settings, get_velum_settings
from scripts.precedentes.common import GOLD_CSV, read_json, scratch, write_json


class Match(BaseModel):
    obs_id: str
    finding_id: str
    reason: str = Field(description="Una oración: qué pide en concreto la observación y la advertencia.")


class Matches(BaseModel):
    matches: list[Match]


INSTRUCTIONS = """\
Eres un juez estricto. Recibes advertencias escritas ANTES del ingreso de una DIA (cada una con id,
tema y una pregunta) y las observaciones reales que el SEA hizo después en el primer ICSARA de esa DIA.
Para cada observación, decide si alguna advertencia anticipa la MISMA petición concreta (mismo objeto y
misma acción pedida: p. ej. "medidas de control de emisiones de los grupos electrógenos" anticipa una
observación que pide justificar esas emisiones; un tema general parecido NO basta). Lista solo los
pares que cumplen ese criterio estricto; a lo más una advertencia por observación (la más cercana).
Usa solo los ids recibidos."""


def warnings(findings: list[dict[str, object]]) -> list[dict[str, object]]:
    return [
        {"id": f"F{i:02d}", "theme": f["theme"], "advice": f["advice"]}
        for i, f in enumerate(findings, start=1)
        if f["status"] != "cubierto"
    ]


async def run() -> dict[str, object]:
    findings = read_json(scratch("findings_raw.json"))["findings"]
    obs: dict[str, str] = read_json(scratch("st5_icsara1.json"))
    warns = warnings(findings)
    prompt = "\n\n".join(
        [
            "# Advertencias del agente (antes del ingreso)",
            json.dumps(warns, ensure_ascii=False),
            "# Observaciones reales del SEA (primer ICSARA)",
            json.dumps([{"id": k, "text": v} for k, v in obs.items()], ensure_ascii=False),
        ]
    )
    settings: ModelEndpointSettings = get_velum_settings() if "--velum" in sys.argv else get_openai_settings()
    started = time.monotonic()
    async with model_http_client() as client:
        result = await model_agent(settings, client, Matches, INSTRUCTIONS).run(prompt)
    duration = time.monotonic() - started
    warn_ids = {w["id"] for w in warns}
    seen: set[str] = set()
    valid = []
    for match in result.output.matches:
        if match.obs_id in obs and match.finding_id in warn_ids and match.obs_id not in seen:
            seen.add(match.obs_id)
            valid.append(match.model_dump())
    with GOLD_CSV.open(encoding="utf-8") as handle:
        labels = {row["obs_id"]: row["label"] for row in csv.DictReader(handle)}
    usage = result.usage
    return {
        "model": settings.model,
        "duration_s": round(duration, 1),
        "usage": {"input_tokens": usage.input_tokens, "output_tokens": usage.output_tokens},
        "matches": valid,
        "total": len(labels),
        "detectable_total": sum(1 for v in labels.values() if v == "pre_filing_detectable"),
        "matched": len(valid),
        "matched_detectable": sum(1 for m in valid if labels.get(m["obs_id"]) == "pre_filing_detectable"),
    }


def main() -> None:
    raw = asyncio.run(run())
    write_json(scratch("measure_raw.json"), raw)
    print({k: v for k, v in raw.items() if k != "matches"})


if __name__ == "__main__":
    main()
