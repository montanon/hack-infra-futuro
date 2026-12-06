"""What the voice routes need (``VoiceDep``), and how voice errors become HTTP statuses.

Statuses, decided before the first audio byte:

- 422: the request is wrong: empty or too long text, a malformed or refused voice.
- 503: try again later: voice not configured, no free slot, ElevenLabs busy or unreachable.
- 502: ElevenLabs or our account failed: key rejected, credits spent, our own configuration
  refused, a server error, or no audio at all.
"""

from typing import Annotated

from fastapi import Depends, FastAPI, Request, status
from fastapi.responses import JSONResponse

from platform_api.services.voice import (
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

# Request fields we set from settings, not the caller: ElevenLabs refusing one is our fault (502).
_OUR_PARAMS = frozenset({"model_id", "output_format", "language_code"})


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
