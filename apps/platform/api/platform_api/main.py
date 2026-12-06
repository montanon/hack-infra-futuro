"""ASGI entry point; run it with ``make dev-platform-api`` (dev sign-in). A bare ``uvicorn`` start
leaves ``PLATFORM_AUTH_MODE`` unset unless the environment or ``.env`` sets it, and unset refuses
every write (ADR-0029)."""

import asyncio
import threading
from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware

from hif_db.service import get_database_service
from platform_api.api.llm import add_llm_error_handlers
from platform_api.api.routers import (
    auth,
    cases,
    documents,
    health,
    icsara,
    items,
    llm,
    notifications,
    participation,
    precedentes,
    projects,
    similares,
    simulations,
    voice,
)
from platform_api.api.voice import add_voice_error_handlers
from platform_api.services import map_cache
from platform_api.services.auth import load_authenticator
from platform_api.services.llm import velum_http_client
from platform_api.services.notifications import inbox
from platform_api.services.notifications.settings import get_notify_settings
from platform_api.services.notifications.worker import delivery_pass, run_worker
from platform_api.settings import get_settings


@asynccontextmanager
async def _notification_worker(enabled: bool) -> AsyncGenerator[None]:
    """Run the delivery worker beside the API while it serves (ADR-0028), when enabled."""
    if not enabled:
        yield
        return
    settings = get_notify_settings()
    stop = asyncio.Event()
    deliveries = delivery_pass(settings, stop)
    task = asyncio.create_task(run_worker(deliveries.run, interval=settings.interval_seconds, stop=stop))
    try:
        yield
    finally:
        stop.set()  # the pass in flight finishes its current send, then returns
        await task
        deliveries.close()


def _warm_map_cache() -> None:
    """Build the national map answer in the background: start-up does not wait, the first visitor does not either."""
    threading.Thread(
        target=map_cache.warm, args=(lambda: get_database_service().read(),), name="map-warm", daemon=True
    ).start()


def create_app(*, worker: bool, warm_map: bool = False) -> FastAPI:
    """``worker``: run the notification delivery worker in the app's lifespan. ``warm_map``: build the national
    map answer at start-up (HIF-247). Tests pass neither."""

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncGenerator[None]:
        if warm_map:
            _warm_map_cache()
        # One Velum connection pool for the app's lifetime (ADR-0026); it needs no key to open.
        async with velum_http_client() as client, _notification_worker(worker):
            app.state.velum_client = client
            yield

    settings = get_settings()
    app = FastAPI(title="hif-platform", version="0.1.0", lifespan=lifespan)
    # Chosen once: a cognito mode with missing settings stops the start-up here (ADR-0029).
    app.state.authenticator = load_authenticator(settings)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_methods=["*"],
        allow_headers=["*"],
        # The voice route reports ElevenLabs' request id and the characters billed in headers.
        expose_headers=["X-Voice-Request-Id", "X-Voice-Character-Cost"],
    )
    # The national map is ~30k points, ~10 MB of JSON: gzip cuts it ~10x for any client that asks.
    # Small bodies (health, errors) stay plain; the web's nginx proxies the encoded body through.
    app.add_middleware(GZipMiddleware, minimum_size=1024)
    app.include_router(auth.router, prefix="/api")
    app.include_router(health.router, prefix="/api")
    app.include_router(items.router, prefix="/api")
    app.include_router(projects.router, prefix="/api")
    app.include_router(similares.router, prefix="/api")
    app.include_router(cases.router, prefix="/api")
    app.include_router(simulations.router, prefix="/api")
    app.include_router(llm.router, prefix="/api")
    app.include_router(icsara.router, prefix="/api")
    app.include_router(documents.router, prefix="/api")
    app.include_router(voice.router, prefix="/api")
    app.include_router(notifications.router, prefix="/api")
    app.add_exception_handler(inbox.InactiveUserError, notifications.inactive_to_403)
    app.include_router(participation.router, prefix="/api")
    app.include_router(precedentes.router, prefix="/api")
    add_llm_error_handlers(app)
    add_voice_error_handlers(app)
    return app


app = create_app(worker=get_notify_settings().worker_enabled, warm_map=True)
