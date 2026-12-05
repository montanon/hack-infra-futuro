"""ASGI entry point: ``uv run uvicorn app.main:app --reload``."""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes import router
from app.settings import get_settings


def create_app() -> FastAPI:
    app = FastAPI(title="hack-infra-futuro", version="0.1.0")
    app.add_middleware(
        CORSMiddleware,
        allow_origins=get_settings().cors_origins,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.include_router(router, prefix="/api")
    return app


app = create_app()
