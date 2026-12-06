"""Routes that run a language model. Take ``VelumSettingsDep`` and ``VelumClientDep`` from
``platform_api.api.llm``; its error handlers map model failures to 502/503 (ADR-0026)."""

from fastapi import APIRouter

router = APIRouter()
