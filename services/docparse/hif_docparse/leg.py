"""The child process that holds the engine (ADR-0026).

The models load once, in a spawned child, and stay loaded between documents. The server talks to the child over a
pipe, one document at a time. When a parse runs past its deadline or the child dies (a native crash in a PDF
library, the kernel's OOM killer), the server kills the child's whole process group, so Tesseract dies with it, and
starts a new child in the background. The server itself never loads a model and never crashes with a document.
"""

import logging
import multiprocessing
import os
import shutil
import signal
import tempfile
import threading
import time
from enum import StrEnum
from multiprocessing.connection import Connection
from multiprocessing.process import BaseProcess
from pathlib import Path
from typing import Any

from hif_docparse.engine import EngineError, EngineOutput, load_factory
from hif_docparse.settings import Settings

log = logging.getLogger("hif_docparse.leg")

_THREAD_ENV = ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "OMP_THREAD_LIMIT")


class LegState(StrEnum):
    STARTING = "starting"  # loading and warming the models
    READY = "ready"
    FAILED = "failed"  # more than ``max_restarts`` starts in a row failed; a person has to look
    CLOSED = "closed"


class LegUnavailableError(Exception):
    """The child is starting, restarting or failed."""


class LegTimeoutError(Exception):
    """The parse ran past its deadline; the child was killed."""


class LegDiedError(Exception):
    """The child died during the parse."""


def _child_main(conn: Connection, target: str, settings_json: str, scratch: str) -> None:
    os.setpgid(0, 0)  # its own process group, so one kill also reaches Tesseract and other helpers
    os.environ["TMPDIR"] = scratch  # docling's and Tesseract's page images land here; the parent removes it
    tempfile.tempdir = scratch
    settings = Settings.model_validate_json(settings_json)
    for name in _THREAD_ENV:  # before torch is imported: native pools read these once
        os.environ.setdefault(name, str(settings.num_threads))
    try:
        engine = load_factory(target)(settings)
        engine.warm()
    except Exception as exc:  # noqa: BLE001  any start failure goes to the parent, which retries with backoff
        conn.send({"type": "failed", "error": type(exc).__name__})
        return
    conn.send({"type": "ready", "fingerprint": engine.fingerprint()})
    while True:
        try:
            request: dict[str, Any] = conn.recv()
        except EOFError:
            return
        try:
            output = engine.parse(
                Path(request["path"]), max_pages=request["max_pages"], include_document=request["include_document"]
            )
            conn.send({"type": "ok", "output": output})
        except EngineError as exc:
            conn.send({"type": "error", "kind": exc.kind, "detail": str(exc)})
        except MemoryError:
            conn.send({"type": "error", "kind": "memory", "detail": "MemoryError"})
        except Exception as exc:  # noqa: BLE001  the child's boundary; the class name only, a message can quote the document
            conn.send({"type": "error", "kind": "internal", "detail": type(exc).__name__})


class Leg:
    def __init__(self, settings: Settings) -> None:
        self._settings = settings
        self._ctx = multiprocessing.get_context("spawn")
        self._parse_lock = threading.Lock()
        self._state_lock = threading.Lock()
        self._state = LegState.STARTING
        self._failures = 0
        self._generation = 0
        self._process: BaseProcess | None = None
        self._conn: Connection | None = None
        self._scratch = ""
        self.fingerprint: dict[str, str] = {}

    @property
    def state(self) -> LegState:
        """The state, noticing a child that died while idle (the OOM killer between two requests)."""
        process, conn = self._process, self._conn
        if self._state is LegState.READY and process is not None and conn is not None and not process.is_alive():
            log.error("engine died while idle pid=%s", process.pid)
            self._restart(process, conn)
        return self._state

    def start(self) -> None:
        self._spawn()

    def _spawn(self) -> None:
        with self._state_lock:
            if self._state is LegState.CLOSED:
                return
            self._state = LegState.STARTING
            self._generation += 1
            generation = self._generation
        threading.Thread(target=self._boot, args=(generation,), name="docparse-leg-boot", daemon=True).start()

    def _boot(self, generation: int) -> None:
        try:
            self._start_child(generation)
        except Exception:
            log.exception("engine failed to spawn")
            self._failed_start(generation, "spawn")

    def _start_child(self, generation: int) -> None:
        root = self._settings.work_dir or None
        if root:
            Path(root).mkdir(parents=True, exist_ok=True)
        scratch = tempfile.mkdtemp(prefix="docparse-leg-", dir=root)
        parent, child = self._ctx.Pipe()
        process = self._ctx.Process(
            target=_child_main,
            args=(child, self._settings.engine, self._settings.model_dump_json(), scratch),
            name="docparse-leg",
            daemon=True,
        )
        process.start()
        child.close()
        message: dict[str, Any] = {"type": "timeout"}
        try:
            if parent.poll(self._settings.ready_timeout_s):
                message = parent.recv()
        except (EOFError, OSError):
            message = {"type": "died"}
        with self._state_lock:
            current = generation == self._generation and self._state is LegState.STARTING
            if current and message["type"] == "ready":
                self._process, self._conn, self._scratch = process, parent, scratch
                self.fingerprint = message["fingerprint"]
                self._failures = 0
                self._state = LegState.READY
                log.info("engine ready pid=%s", process.pid)
                return
        _kill(process, scratch)
        parent.close()
        if current:
            self._failed_start(generation, message.get("error", message["type"]))

    def _failed_start(self, generation: int, reason: str) -> None:
        if generation != self._generation:
            return
        self._failures += 1
        log.error("engine failed to start: %s (attempt %d)", reason, self._failures)
        if self._failures > self._settings.max_restarts:
            with self._state_lock:
                if self._state is LegState.STARTING:
                    self._state = LegState.FAILED
            return
        time.sleep(min(2.0**self._failures, 30.0))
        self._spawn()

    def parse(self, path: Path, *, max_pages: int, include_document: bool) -> EngineOutput:
        with self._parse_lock:
            conn, process = self._conn, self._process
            if self.state is not LegState.READY or conn is None or process is None:
                raise LegUnavailableError(self._state.value)
            try:
                conn.send({"path": str(path), "max_pages": max_pages, "include_document": include_document})
                if not conn.poll(self._settings.timeout_s):
                    self._restart(process, conn)
                    raise LegTimeoutError
                message: dict[str, Any] = conn.recv()
            except (EOFError, OSError) as exc:  # the pipe closed: the child is gone
                self._restart(process, conn)
                raise LegDiedError from exc
        if message["type"] == "ok":
            output: EngineOutput = message["output"]
            return output
        error = EngineError(message["detail"])
        error.kind = message["kind"]
        raise error

    def _restart(self, process: BaseProcess, conn: Connection) -> None:
        with self._state_lock:
            if self._process is not process:  # someone else already restarted this child
                return
            scratch = self._scratch
            self._conn = self._process = None
            if self._state is LegState.READY:
                self._state = LegState.STARTING
        _kill(process, scratch)
        conn.close()
        self._spawn()

    def close(self) -> None:
        with self._state_lock:
            self._state = LegState.CLOSED
            self._generation += 1
            process, conn, scratch = self._process, self._conn, self._scratch
            self._conn = self._process = None
        if process is not None:
            _kill(process, scratch)
        if conn is not None:
            conn.close()


def _kill(process: BaseProcess, scratch: str) -> None:
    """Kill the child's process group, then remove its scratch: a SIGKILL skips every cleanup handler."""
    if process.pid is not None:
        try:
            os.killpg(process.pid, signal.SIGKILL)
        except (ProcessLookupError, PermissionError):  # already gone, or not yet its own group leader
            process.kill()
    process.join(timeout=5)
    shutil.rmtree(scratch, ignore_errors=True)
