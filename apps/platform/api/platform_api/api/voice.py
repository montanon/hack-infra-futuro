"""Voice routes (text-to-speech), and how voice errors become HTTP statuses.

Only signed-in callers reach ElevenLabs (``CallerDep``, ADR-0029), so nobody anonymous spends the
account's credits. There is no speech-to-text route: recordings of citizens are not sent to
ElevenLabs for now (decision of 2026-12-06, HIF-149).

Statuses, decided before the first audio byte:

- 422: the request is wrong: empty or too long text, a malformed or refused voice.
- 503: try again later: voice not configured, no free slot, ElevenLabs busy or unreachable.
- 502: ElevenLabs or our account failed: key rejected, credits spent, our own configuration
  refused, a server error, or no audio at all.
"""

import threading
from collections.abc import Iterator
from contextlib import ExitStack
from typing import Annotated, Any

from fastapi import APIRouter, Depends, FastAPI, Request, status
from fastapi.responses import JSONResponse, StreamingResponse
from starlette.types import Receive, Scope, Send

from platform_api.api.auth import CallerDep
from platform_api.api.schemas import SpeechIn
from platform_api.services.voice import (
    ApiFailure,
    Voice,
    VoiceAuthError,
    VoiceBusyError,
    VoiceError,
    VoiceInputError,
    VoiceNotConfiguredError,
    VoiceOutOfCreditsError,
    VoiceRejectedError,
    VoiceServerError,
    VoiceUnavailableError,
    get_voice,
)

VoiceDep = Annotated[Voice, Depends(get_voice)]

router = APIRouter()

# Request fields we set from settings, not the caller: ElevenLabs refusing one is our fault (502).
_OUR_PARAMS = frozenset({"model_id", "output_format", "language_code"})

_ERRORS: dict[int | str, dict[str, Any]] = {
    401: {"description": "No valid sign-in"},
    422: {"description": "Empty or too long text, or a voice ElevenLabs refuses"},
    502: {"description": "ElevenLabs or our account failed (key, credits, configuration, server error)"},
    503: {"description": "Voice not configured, or busy: try again shortly"},
}


class _Audio:
    """The audio chunks, owning the ElevenLabs response and its concurrency slot.

    ``close()`` releases both. It is idempotent and safe from any thread: Starlette reads the
    chunks in a worker thread, and closes from the event loop when the stream ends or the client
    goes away.
    """

    def __init__(self, stack: ExitStack, chunks: Iterator[bytes]) -> None:
        self._stack = stack
        self._chunks = chunks
        self._head: list[bytes] = []
        self._lock = threading.Lock()
        self._closed = False

    def prime(self) -> bool:
        """Read the first chunk now, so a failure before any audio still gets its status.
        False when ElevenLabs sent no audio at all."""
        for chunk in self._chunks:
            if chunk:
                self._head.append(chunk)
                return True
        return False

    def __iter__(self) -> Iterator[bytes]:
        return self

    def __next__(self) -> bytes:
        if self._head:
            return self._head.pop()
        try:
            return next(self._chunks)
        except BaseException:  # the end (StopIteration) or a failure: either way, release now
            self.close()
            raise

    def close(self) -> None:
        with self._lock:
            if self._closed:
                return
            self._closed = True
        self._stack.close()


class _AudioResponse(StreamingResponse):
    """Closes the audio however the response ends: fully sent, client gone (ASGI 2.4+ raises
    ``ClientDisconnect`` here, and then no background task would run), cancelled, or failed."""

    def __init__(self, audio: _Audio, *, media_type: str, headers: dict[str, str]) -> None:
        super().__init__(audio, media_type=media_type, headers=headers)
        self._audio = audio

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        try:
            await super().__call__(scope, receive, send)
        finally:
            self._audio.close()


@router.post(
    "/voice/speech",
    operation_id="synthesizeSpeech",
    response_class=StreamingResponse,
    responses={200: {"content": {"audio/mpeg": {}}, "description": "The audio, streamed"}, **_ERRORS},
)
def synthesize_speech(payload: SpeechIn, voice: VoiceDep, _caller: CallerDep) -> StreamingResponse:
    """Read ``text`` aloud with ``voice_id``. The ``X-Voice-*`` headers carry ElevenLabs' request id
    and the characters billed."""
    stack = ExitStack()
    speech = stack.enter_context(voice.stream(payload.text, voice_id=payload.voice_id))
    audio = _Audio(stack, iter(speech.chunks))
    try:
        if not audio.prime():
            raise VoiceServerError(
                ApiFailure(
                    status=status.HTTP_200_OK,
                    type="unexpected_response",
                    code="empty_audio",
                    message="ElevenLabs sent no audio",
                    request_id=speech.receipt.request_id,
                    param=None,
                )
            )
        headers: dict[str, str] = {}
        if speech.receipt.request_id is not None:
            headers["X-Voice-Request-Id"] = speech.receipt.request_id
        if speech.receipt.character_cost is not None:
            headers["X-Voice-Character-Cost"] = str(speech.receipt.character_cost)
        return _AudioResponse(audio, media_type=speech.media_type, headers=headers)
    except BaseException:
        audio.close()
        raise


def _ours(exc: VoiceRejectedError) -> bool:
    return exc.failure.param in _OUR_PARAMS


def _status(exc: VoiceError) -> int:
    if isinstance(exc, VoiceRejectedError) and _ours(exc):
        return status.HTTP_502_BAD_GATEWAY
    if isinstance(exc, VoiceInputError | VoiceRejectedError):
        return status.HTTP_422_UNPROCESSABLE_CONTENT
    if isinstance(exc, VoiceServerError):
        transient = exc.failure.status == status.HTTP_503_SERVICE_UNAVAILABLE
        return status.HTTP_503_SERVICE_UNAVAILABLE if transient else status.HTTP_502_BAD_GATEWAY
    if isinstance(exc, VoiceNotConfiguredError | VoiceBusyError | VoiceUnavailableError):
        return status.HTTP_503_SERVICE_UNAVAILABLE
    return status.HTTP_502_BAD_GATEWAY  # VoiceAuthError, VoiceOutOfCreditsError


def _detail(exc: VoiceError) -> str:
    """What the caller may see. ElevenLabs' own text reaches them only when it is about their
    request (a refused voice); failures on our side get a fixed message."""
    if isinstance(exc, VoiceInputError | VoiceNotConfiguredError):
        return str(exc)
    if isinstance(exc, VoiceRejectedError) and not _ours(exc):
        return f"ElevenLabs refused the request: {exc.failure.message}"
    if isinstance(exc, VoiceBusyError) or _status(exc) == status.HTTP_503_SERVICE_UNAVAILABLE:
        return "the voice service is busy or unreachable, try again shortly"
    if isinstance(exc, VoiceAuthError | VoiceOutOfCreditsError | VoiceRejectedError):
        return "the voice service is unavailable"
    return "the voice service failed"


def _voice_failed(_request: Request, exc: Exception) -> JSONResponse:
    if not isinstance(exc, VoiceError):  # registered for VoiceError only
        raise exc
    return JSONResponse(status_code=_status(exc), content={"detail": _detail(exc)})


def add_voice_error_handlers(app: FastAPI) -> None:
    app.add_exception_handler(VoiceError, _voice_failed)
