"""ASGI entry point: ``uv run uvicorn platform_api.main:app --reload --port 8000``."""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from platform_api.api.routes import router
from platform_api.services.auth import load_authenticator
from platform_api.settings import get_settings


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(title="hif-platform", version="0.1.0")
    # Chosen once: a cognito mode with missing settings stops the start-up here (ADR-0026).
    app.state.authenticator = load_authenticator(settings)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.include_router(router, prefix="/api")
    return app


app = create_app()
