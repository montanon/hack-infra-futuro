"""ASGI entry point: ``uv run uvicorn platform_api.main:app --reload --port 8000``."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from platform_api.api import participation
from platform_api.api.llm import add_llm_error_handlers
from platform_api.api.routes import router
from platform_api.services.auth import load_authenticator
from platform_api.services.llm import velum_http_client
from platform_api.settings import get_settings


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    # One Velum connection pool for the app's lifetime (ADR-0026); it needs no key to open.
    async with velum_http_client() as client:
        app.state.velum_client = client
        yield


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(title="hif-platform", version="0.1.0", lifespan=lifespan)
    # Chosen once: a cognito mode with missing settings stops the start-up here (ADR-0029).
    app.state.authenticator = load_authenticator(settings)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.include_router(router, prefix="/api")
    app.include_router(participation.router, prefix="/api")
    add_llm_error_handlers(app)
    return app


app = create_app()
