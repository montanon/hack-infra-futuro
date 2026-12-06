"""What a route needs to run an agent (ADR-0026), and how model failures become HTTP statuses.

A route takes ``settings: VelumSettingsDep`` and ``client: VelumClientDep`` and builds its agent with
``velum_agent(settings, client, OutputType, instructions)``. Errors need no try/except in the route:

- no ``PLATFORM_VELUM_API_KEY`` → 503, naming the variable;
- Velum still failing after retries and fallbacks → 503 (busy, down, unreachable) or 502 (anything
  else it rejected or returned that we could not use).
"""

from typing import Annotated

import httpx2
from fastapi import Depends, FastAPI, Request, status
from fastapi.responses import JSONResponse
from pydantic_ai.exceptions import ModelAPIError

from platform_api.services.llm import TRANSIENT_FAILURES
from platform_api.settings import LLMNotConfiguredError, VelumSettings, get_velum_settings


def get_velum_client(request: Request) -> httpx2.AsyncClient:
    """The app's shared Velum client, opened and closed by its lifespan."""
    client: httpx2.AsyncClient = request.app.state.velum_client
    return client


VelumClientDep = Annotated[httpx2.AsyncClient, Depends(get_velum_client)]
VelumSettingsDep = Annotated[VelumSettings, Depends(get_velum_settings)]


def _not_configured(_request: Request, exc: Exception) -> JSONResponse:
    return JSONResponse(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, content={"detail": str(exc)})


def _model_failed(_request: Request, exc: Exception) -> JSONResponse:
    transient = isinstance(exc, TRANSIENT_FAILURES)
    code = status.HTTP_503_SERVICE_UNAVAILABLE if transient else status.HTTP_502_BAD_GATEWAY
    detail = "the language model is unavailable, try again shortly" if transient else "the language model failed"
    return JSONResponse(status_code=code, content={"detail": detail})


def add_llm_error_handlers(app: FastAPI) -> None:
    app.add_exception_handler(LLMNotConfiguredError, _not_configured)
    app.add_exception_handler(ModelAPIError, _model_failed)
