"""Voice routes (text-to-speech), and how voice errors become HTTP statuses.

Only signed-in callers reach ElevenLabs (``CallerDep``, ADR-0029), so nobody anonymous spends the
account's credits. There is no speech-to-text route: recordings of citizens are not sent to
ElevenLabs for now (decision of 2026-12-06, HIF-149).

Statuses, decided before the first audio byte:

- 422: the request is wrong: empty or too long text, a malformed or refused voice.
- 503: try again later: voice not configured, no free slot, ElevenLabs busy or unreachable.
- 502: ElevenLabs or our account failed: key rejected, credits spent, a server error.
"""

import itertools
from collections.abc import Iterator
from contextlib import ExitStack
from typing import Annotated, Any

from fastapi import APIRouter, Depends, FastAPI, Request, status
from fastapi.responses import JSONResponse, StreamingResponse

from platform_api.api.auth import CallerDep
from platform_api.api.schemas import SpeechIn
from platform_api.services.voice import (
    SpeechStream,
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

_ERRORS: dict[int | str, dict[str, Any]] = {
    401: {"description": "No valid sign-in"},
    422: {"description": "Empty or too long text, or a voice ElevenLabs refuses"},
    502: {"description": "ElevenLabs or our account failed (key, credits, server error)"},
    503: {"description": "Voice not configured, or busy: try again shortly"},
}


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
    chunks = _owned(stack, speech)
    # The first chunk is read here, so a failure before any audio still gets its status, and the
    # generator is started: if the response is dropped unsent, closing it releases the slot.
    first = next(chunks, b"")
    headers: dict[str, str] = {}
    if speech.receipt.request_id is not None:
        headers["X-Voice-Request-Id"] = speech.receipt.request_id
    if speech.receipt.character_cost is not None:
        headers["X-Voice-Character-Cost"] = str(speech.receipt.character_cost)
    return StreamingResponse(itertools.chain([first], chunks), media_type=speech.media_type, headers=headers)


def _owned(stack: ExitStack, speech: SpeechStream) -> Iterator[bytes]:
    """The audio chunks; the ElevenLabs response and its slot are released when this ends or closes."""
    with stack:
        yield from speech.chunks


def _status(exc: VoiceError) -> int:
    if isinstance(exc, VoiceInputError | VoiceRejectedError):
        return status.HTTP_422_UNPROCESSABLE_CONTENT
    if isinstance(exc, VoiceServerError):
        transient = exc.failure.status == status.HTTP_503_SERVICE_UNAVAILABLE
        return status.HTTP_503_SERVICE_UNAVAILABLE if transient else status.HTTP_502_BAD_GATEWAY
    if isinstance(exc, VoiceNotConfiguredError | VoiceBusyError | VoiceUnavailableError):
        return status.HTTP_503_SERVICE_UNAVAILABLE
    return status.HTTP_502_BAD_GATEWAY  # VoiceAuthError, VoiceOutOfCreditsError


def _detail(exc: VoiceError) -> str:
    """What the caller may see. Our key or credits failing is our problem, not theirs: no details."""
    if isinstance(exc, VoiceAuthError | VoiceOutOfCreditsError):
        return "the voice service is unavailable"
    return str(exc)


def _voice_failed(_request: Request, exc: Exception) -> JSONResponse:
    if not isinstance(exc, VoiceError):  # only registered for VoiceError
        raise exc
    return JSONResponse(status_code=_status(exc), content={"detail": _detail(exc)})


def add_voice_error_handlers(app: FastAPI) -> None:
    app.add_exception_handler(VoiceError, _voice_failed)
