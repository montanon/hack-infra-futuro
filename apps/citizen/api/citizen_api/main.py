"""ASGI entry point: ``uv run uvicorn citizen_api.main:app --reload --port 8001``."""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from citizen_api.api.routes import router
from citizen_api.settings import get_settings


def create_app() -> FastAPI:
    app = FastAPI(title="hif-citizen", version="0.1.0")
    app.add_middleware(
        CORSMiddleware,
        allow_origins=get_settings().cors_origins,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.include_router(router, prefix="/api")
    return app


app = create_app()
