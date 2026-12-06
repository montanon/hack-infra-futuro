"""The HTTP service (ADR-0032). One heavy parse at a time; the engine lives in a child process (``leg``).

``POST /parse`` takes the file as the raw request body. The response is a ``ParseResult``, or a ``Problem`` with a
status that says whether to retry: 503 (busy or starting, with ``Retry-After``), 504 (timed out), 502 (the
engine died) and 408 (slow upload) may succeed later; 400, 413, 415 and 507 (out of memory) will not. A failure
is never an empty 200.

``POST /unpack`` takes an archive (ZIP, RAR, 7z) and returns a stored ZIP: ``manifest.json`` first (every entry,
its normalized path, sha256, media type and whether ``/parse`` supports it), then ``members/<sha256>`` for each
supported member (HIF-153). It runs beside parsing, one unpack at a time; the same statuses apply.
"""

import asyncio
import hashlib
import json
import logging
import shutil
import tempfile
import time
import zipfile
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Annotated

from fastapi import FastAPI, Query, Request
from fastapi.responses import FileResponse, JSONResponse, Response
from starlette.background import BackgroundTask
from starlette.concurrency import run_in_threadpool
from starlette.requests import ClientDisconnect

from hif_docparse import unpack
from hif_docparse.contract import PageOut, ParseResult, Problem, Source
from hif_docparse.engine import OUTPUT_REVISION, EngineError, EngineOutput, ParseOptions
from hif_docparse.leg import Leg, LegDiedError, LegState, LegTimeoutError, LegUnavailableError
from hif_docparse.settings import Settings
from hif_docparse.sniff import UnsupportedError, archive_kind, sniff_file

log = logging.getLogger("hif_docparse.server")

_ENGINE_STATUS = {
    "unparseable": 400,
    "encrypted": 400,
    "page_out_of_range": 400,
    "too_large": 413,
    "memory": 507,
    "timeout": 504,
    "internal": 500,
}


def problem(status: int, error: str, detail: str, *, retry_after: int = 0) -> JSONResponse:
    headers = {"Retry-After": str(retry_after)} if retry_after else None
    return JSONResponse(Problem(error=error, detail=detail).model_dump(), status_code=status, headers=headers)


class ParseService:
    """Receives a file, checks it, and runs it through the leg in the one heavy slot."""

    def __init__(self, settings: Settings, leg: Leg) -> None:
        self.settings = settings
        self.leg = leg
        self.slot = asyncio.Semaphore(1)
        self.admitted = 0  # requests past admission: uploading, queued or running

    async def parse(self, request: Request, options: ParseOptions) -> JSONResponse:
        refused = self._admit()
        if refused is not None:
            return refused
        self.admitted += 1
        try:
            return await self._parse_admitted(request, options)
        finally:
            self.admitted -= 1

    async def _parse_admitted(self, request: Request, options: ParseOptions) -> JSONResponse:
        with tempfile.TemporaryDirectory(prefix="docparse-", dir=self.settings.work_dir or None) as tmp:
            received = await _receive(request, Path(tmp) / "upload", self.settings)
            if isinstance(received, JSONResponse):
                return received
            path, source = received
            claimed = request.headers.get("x-content-sha256", "").lower()
            if claimed and claimed != source.sha256:
                return problem(400, "sha256_mismatch", "the body's sha256 differs from X-Content-SHA256")
            try:
                kind = sniff_file(path)
            except UnsupportedError as exc:
                return problem(415, "unsupported_format", str(exc))
            source = source.model_copy(update={"media_type": kind.media_type})
            named = path.rename(path.with_name(f"{source.sha256}{kind.suffix}"))  # the engine reads the suffix
            started = time.monotonic()
            outcome = await self._run_in_slot(named, source.sha256, options)
        if isinstance(outcome, JSONResponse):
            return outcome
        return self._respond(source, outcome, round((time.monotonic() - started) * 1000))

    def _admit(self) -> JSONResponse | None:
        retry = self.settings.retry_after_s
        if self.leg.state is LegState.FAILED:
            return problem(503, "engine_failed", "the engine cannot start", retry_after=retry)
        if self.leg.state is not LegState.READY:
            return problem(503, "starting", "the engine is loading its models", retry_after=retry)
        if self.admitted > self.settings.max_waiting:  # one running plus max_waiting others
            return problem(503, "busy", "too many documents waiting", retry_after=retry)
        return None

    async def _run_in_slot(self, path: Path, sha256: str, options: ParseOptions) -> JSONResponse | EngineOutput:
        async with self.slot:
            return await self._run(path, sha256, options)

    async def _run(self, path: Path, sha256: str, options: ParseOptions) -> JSONResponse | EngineOutput:
        settings = self.settings
        try:
            return await run_in_threadpool(self.leg.parse, path, options)
        except LegUnavailableError:
            return problem(503, "starting", "the engine is restarting", retry_after=settings.retry_after_s)
        except LegTimeoutError:
            log.warning("timeout sha256=%s after %.0fs", sha256, settings.timeout_s)
            return problem(504, "timeout", f"the parse ran past {settings.timeout_s:.0f}s; the engine was restarted")
        except LegDiedError:
            log.error("engine died sha256=%s", sha256)
            return problem(502, "engine_died", "the engine died on this document and was restarted")
        except EngineError as exc:
            log.warning("failed sha256=%s kind=%s", sha256, exc.kind)
            return problem(_ENGINE_STATUS.get(exc.kind, 500), exc.kind, str(exc))

    def _respond(self, source: Source, outcome: EngineOutput, duration_ms: int) -> JSONResponse:
        result = ParseResult(
            source=source,
            engine=self.leg.fingerprint,
            config_sha256=self.settings.config_sha256(),
            status=outcome["status"],
            paginated=outcome["paginated"],
            page_count=outcome["page_count"],
            truncated=outcome["truncated"],
            pages=[PageOut.model_validate(page) for page in outcome["pages"]],
            errors=outcome["errors"],
            duration_ms=duration_ms,
            document=outcome.get("document"),
        )
        log.info(
            "parsed sha256=%s media_type=%s pages=%d/%d status=%s ms=%d",
            source.sha256,
            source.media_type,
            len(result.pages),
            result.page_count,
            result.status,
            duration_ms,
        )
        return JSONResponse(result.model_dump(mode="json"))


def build_app(settings: Settings, leg: Leg) -> FastAPI:
    service = ParseService(settings, leg)

    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        _sweep(settings)
        leg.start()
        yield
        leg.close()

    app = FastAPI(title="docparse", version="0.1.0", lifespan=lifespan)
    app.state.service = service

    @app.get("/health")
    def health() -> JSONResponse:
        """Liveness: fails only when the engine cannot start at all, so the orchestrator replaces the task."""
        status = 503 if leg.state is LegState.FAILED else 200
        return JSONResponse({"engine": leg.state.value, "admitted": service.admitted}, status_code=status)

    @app.get("/ready")
    def ready() -> JSONResponse:
        status = 200 if leg.state is LegState.READY else 503
        return JSONResponse({"engine": leg.state.value}, status_code=status)

    @app.get("/version")
    def version() -> JSONResponse:
        return JSONResponse({"engine": leg.fingerprint, "config_sha256": settings.config_sha256()})

    @app.post(
        "/parse",
        response_model=ParseResult,
        responses={code: {"model": Problem} for code in (400, 408, 413, 415, 500, 502, 503, 504, 507)},
    )
    async def parse(
        request: Request,
        max_pages: Annotated[int, Query(ge=1, le=settings.max_pages)] = settings.max_pages,
        first_page: Annotated[int, Query(ge=1)] = 1,
        include_document: bool = False,
    ) -> JSONResponse:
        """Send the file as the raw body. Never an empty 200: see the module docstring for each status."""
        return await service.parse(request, ParseOptions(first_page, max_pages, include_document))

    unpack_slot = asyncio.Semaphore(1)

    @app.post(
        "/unpack",
        response_class=FileResponse,
        responses={
            200: {"content": {"application/zip": {}}, "description": "manifest.json first, then members/<sha256>"},
            **{code: {"model": Problem} for code in (400, 408, 413, 415, 503, 504)},
        },
    )
    async def unpack_archive(request: Request) -> Response:
        """Send an archive (ZIP, RAR or 7z) as the raw body; parse each supported member with ``/parse``."""
        if unpack_slot.locked():
            return problem(503, "busy", "an archive is being unpacked", retry_after=settings.retry_after_s)
        async with unpack_slot:
            return await _unpack(request, settings)

    return app


async def _unpack(request: Request, settings: Settings) -> Response:
    started = time.perf_counter()
    tmp = Path(tempfile.mkdtemp(prefix="docparse-unpack-", dir=settings.work_dir or None))
    answer: Response | None = None
    try:
        answer = await _unpack_in(request, settings, tmp, started)
    finally:
        if not isinstance(answer, FileResponse):  # a FileResponse removes the directory once it is sent
            shutil.rmtree(tmp, ignore_errors=True)
    return answer


async def _unpack_in(request: Request, settings: Settings, tmp: Path, started: float) -> Response:
    received = await _receive(request, tmp / "upload", settings)
    if isinstance(received, JSONResponse):
        return received
    path, source = received
    claimed = request.headers.get("x-content-sha256", "").lower()
    if claimed and claimed != source.sha256:
        return problem(400, "sha256_mismatch", "the body's sha256 differs from X-Content-SHA256")
    kind = archive_kind(path)
    if kind is None:
        return problem(415, "unsupported_format", "not an archive (ZIP, RAR or 7z); send documents to /parse")
    source = source.model_copy(update={"media_type": kind.media_type})
    limits = unpack.Limits(
        max_total_bytes=settings.unpack_max_total_bytes,
        max_entries=settings.unpack_max_entries,
        max_member_bytes=settings.max_bytes,
        max_depth=settings.unpack_max_depth,
        timeout_s=settings.unpack_timeout_s,
    )
    try:
        result = await run_in_threadpool(unpack.unpack, path, kind, tmp / "out", limits)
    except EngineError as exc:
        log.warning("unpack failed sha256=%s kind=%s", source.sha256, exc.kind)
        return problem(_ENGINE_STATUS.get(exc.kind, 500), exc.kind, str(exc))
    manifest = {
        "schema_version": 1,
        "source": source.model_dump(),
        "docparse_output": OUTPUT_REVISION,
        "config_sha256": settings.config_sha256(),
        "complete": result.complete,
        "members": result.manifest(),
    }
    bundle = await run_in_threadpool(_bundle, tmp, manifest)
    included = sum(member.included for member in result.members)
    log.info(
        "unpacked sha256=%s entries=%d included=%d complete=%s ms=%d",
        source.sha256,
        len(result.members),
        included,
        result.complete,
        (time.perf_counter() - started) * 1000,
    )
    return FileResponse(bundle, media_type="application/zip", background=BackgroundTask(shutil.rmtree, tmp, True))


def _sweep(settings: Settings) -> None:
    """Remove unpack scratch left by a previous run (a client that left mid-download skips the cleanup)."""
    for stale in Path(settings.work_dir or tempfile.gettempdir()).glob("docparse-unpack-*"):
        shutil.rmtree(stale, ignore_errors=True)


def _bundle(tmp: Path, manifest: dict[str, object]) -> Path:
    """The response: a stored (not recompressed) ZIP, ``manifest.json`` first, then ``members/<sha256>``."""
    bundle = tmp / "unpacked.zip"
    with zipfile.ZipFile(bundle, "w", compression=zipfile.ZIP_STORED, allowZip64=True) as out:
        out.writestr("manifest.json", json.dumps(manifest, ensure_ascii=False, sort_keys=True))
        for member in sorted((tmp / "out" / "members").iterdir()):
            out.write(member, f"members/{member.name}")
            member.unlink()  # the bundle holds it now: do not keep two copies on the scratch disk
    return bundle


async def _receive(request: Request, path: Path, settings: Settings) -> tuple[Path, Source] | JSONResponse:
    try:
        async with asyncio.timeout(settings.upload_timeout_s):
            return await _write_body(request, path, settings.max_bytes)
    except TimeoutError:
        return problem(408, "upload_timeout", f"the body took longer than {settings.upload_timeout_s:.0f}s")
    except ClientDisconnect:  # the client is gone; nobody reads this answer
        return problem(400, "client_disconnected", "the client closed the connection during the upload")


async def _write_body(request: Request, path: Path, max_bytes: int) -> tuple[Path, Source] | JSONResponse:
    declared = request.headers.get("content-length", "")
    if declared.isdigit() and int(declared) > max_bytes:
        return problem(413, "too_large", f"the file is larger than {max_bytes} bytes")
    digest = hashlib.sha256()
    size = 0
    with path.open("wb") as out:
        async for chunk in request.stream():
            size += len(chunk)
            if size > max_bytes:
                return problem(413, "too_large", f"the file is larger than {max_bytes} bytes")
            digest.update(chunk)
            out.write(chunk)
    if size == 0:
        return problem(400, "empty", "the request body is empty: send the file's bytes")
    return path, Source(sha256=digest.hexdigest(), bytes=size, media_type="application/octet-stream")


def create_app() -> FastAPI:
    settings = Settings()
    return build_app(settings, Leg(settings))
