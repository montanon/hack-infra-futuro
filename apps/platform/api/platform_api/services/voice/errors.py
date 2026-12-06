"""Voice errors, and how an ElevenLabs error response becomes one.

Callers catch by meaning, never by where the error came from: ``VoiceBusyError`` covers both our own
concurrency limit and ElevenLabs' 429, ``VoiceUnavailableError`` both a dropped connection and a 5xx.

Error body (https://elevenlabs.io/docs/eleven-api/resources/errors, read 2026-12-06):
``{"detail": {"type", "code", "message", "request_id", "param"}}``; a 422 instead carries
FastAPI's ``{"detail": [{"loc", "msg", "type"}]}``.
"""

import json
from dataclasses import dataclass

import httpx

# 429 codes that mean "not now": ElevenLabs refused the request before doing any work.
RETRYABLE_429_CODES = frozenset({"rate_limit_exceeded", "concurrent_limit_exceeded", "system_busy"})
_HTTP_PAYMENT_REQUIRED = 402
_HTTP_TOO_MANY_REQUESTS = 429
_HTTP_CLIENT_ERRORS = range(400, 500)
_HTTP_SERVICE_UNAVAILABLE = 503


class VoiceError(Exception):
    """Base of every voice error."""


class VoiceNotConfiguredError(VoiceError):
    """No ElevenLabs key is set (``ELEVENLABS_API_KEY``)."""


class VoiceInputError(VoiceError):
    """Rejected before any request: empty text, text over the character cap."""


class VoiceBusyError(VoiceError):
    """Too much at once: no free slot within the wait, or ElevenLabs answered 429. Try later."""


class VoiceUnavailableError(VoiceError):
    """ElevenLabs could not be reached, or failed (5xx).

    ``possible_charge`` is true when the request had been sent before it failed: ElevenLabs may
    have done (and billed) the work, so it is never retried automatically.
    """

    def __init__(self, message: str, *, possible_charge: bool) -> None:
        super().__init__(message)
        self.possible_charge = possible_charge


@dataclass(frozen=True)
class ApiFailure:
    """What an ElevenLabs error response said. ``request_id`` and ``param`` are absent when the
    response does not carry them (a proxy's 502, a 422)."""

    status: int
    type: str
    code: str
    message: str
    request_id: str | None
    param: str | None


class VoiceApiError(VoiceError):
    """ElevenLabs answered with an error; ``failure`` holds what it said."""

    def __init__(self, failure: ApiFailure) -> None:
        # Explicit, not super(): in VoiceServerError the next class in the MRO is
        # VoiceUnavailableError, whose __init__ needs possible_charge.
        VoiceError.__init__(self, f"ElevenLabs {failure.status} {failure.code}: {failure.message}")
        self.failure = failure


class VoiceAuthError(VoiceApiError):
    """401 or 403: the key is wrong, expired, or lacks the scope for this endpoint."""


class VoiceOutOfCreditsError(VoiceApiError):
    """402: the account or the key's credit quota is spent."""


class VoiceRejectedError(VoiceApiError):
    """400, 404, 409 or 422: this request is wrong and will not work on a retry."""


class VoiceRateLimitedError(VoiceApiError, VoiceBusyError):
    """429 from ElevenLabs."""


class VoiceServerError(VoiceApiError, VoiceUnavailableError):
    """5xx, or an answer we cannot read. The request reached ElevenLabs."""

    def __init__(self, failure: ApiFailure) -> None:
        VoiceApiError.__init__(self, failure)
        self.possible_charge = failure.status != _HTTP_SERVICE_UNAVAILABLE


def failure_of(response: httpx.Response) -> ApiFailure:
    """Read an error response (its body must already be read) into an ``ApiFailure``."""
    header_id = response.headers.get("request-id")
    detail = _detail(response)
    if isinstance(detail, dict):
        return ApiFailure(
            status=response.status_code,
            type=_text(detail.get("type")) or _text(detail.get("status")) or "unknown",
            code=_text(detail.get("code")) or _text(detail.get("status")) or "unknown",
            message=_text(detail.get("message")) or response.reason_phrase,
            request_id=_text(detail.get("request_id")) or header_id,
            param=_text(detail.get("param")),
        )
    if isinstance(detail, list):
        problems = [_validation_problem(item) for item in detail]
        return ApiFailure(
            status=response.status_code,
            type="validation_error",
            code="invalid_parameters",
            message="; ".join(problems) or response.reason_phrase,
            request_id=header_id,
            param=None,
        )
    return ApiFailure(
        status=response.status_code,
        type="unknown",
        code="unknown",
        message=response.reason_phrase,
        request_id=header_id,
        param=None,
    )


# The errors page's type table, checked before the status.
_BY_TYPE: dict[str, type[VoiceApiError]] = {
    "authentication_error": VoiceAuthError,
    "authorization_error": VoiceAuthError,
    "payment_required": VoiceOutOfCreditsError,
    "validation_error": VoiceRejectedError,
    "invalid_request": VoiceRejectedError,
    "not_found": VoiceRejectedError,
    "conflict": VoiceRejectedError,
    "rate_limit_error": VoiceRateLimitedError,
    "internal_error": VoiceServerError,
    "service_unavailable": VoiceServerError,
}


def error_for(failure: ApiFailure) -> VoiceApiError:
    """By a known code first, then the documented ``detail.type``, then the HTTP status when the
    type is missing or new."""
    kind = _BY_CODE.get(failure.code) or _BY_TYPE.get(failure.type) or _by_status(failure.status)
    return kind(failure)


# Codes whose meaning differs from their type. `paid_plan_required` comes as a 402 when the
# account's plan cannot use the voice (a library voice on the free plan, seen live 2026-12-06):
# the account still has credits, so the request is wrong for this plan, not out of credits.
_BY_CODE: dict[str, type[VoiceApiError]] = {
    "insufficient_credits": VoiceOutOfCreditsError,
    "paid_plan_required": VoiceRejectedError,
}


def _by_status(status: int) -> type[VoiceApiError]:
    if status in {401, 403}:
        return VoiceAuthError
    if status == _HTTP_PAYMENT_REQUIRED:
        return VoiceOutOfCreditsError
    if status == _HTTP_TOO_MANY_REQUESTS:
        return VoiceRateLimitedError
    if status in _HTTP_CLIENT_ERRORS:
        return VoiceRejectedError
    return VoiceServerError


def is_retryable(failure: ApiFailure) -> bool:
    """True only when ElevenLabs refused the request before doing any work, so a retry
    cannot bill twice: the documented 'not now' 429 codes, and 503."""
    if failure.status == _HTTP_TOO_MANY_REQUESTS:
        return failure.code in RETRYABLE_429_CODES
    return failure.status == _HTTP_SERVICE_UNAVAILABLE


def _detail(response: httpx.Response) -> object:
    try:
        body = response.json()
    except (json.JSONDecodeError, UnicodeDecodeError):
        return None
    return body.get("detail") if isinstance(body, dict) else None


def _text(value: object) -> str | None:
    return value if isinstance(value, str) and value else None


def _validation_problem(item: object) -> str:
    if not isinstance(item, dict):
        return str(item)
    loc = item.get("loc")
    where = ".".join(str(part) for part in loc) if isinstance(loc, list) else ""
    msg = _text(item.get("msg")) or "invalid"
    return f"{where}: {msg}" if where else msg
