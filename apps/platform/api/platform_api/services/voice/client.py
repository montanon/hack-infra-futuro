"""The ElevenLabs client: text-to-speech and speech-to-text over httpx.

Not the official SDK (v2.81.0): it retries billed POSTs on 408/409/429/5xx by default with no
idempotency key, and reads the key from the environment at import. Here a request is retried
only when it provably did no work: it never reached ElevenLabs (connect error), or ElevenLabs
refused it up front (the "not now" 429 codes, 503). Endpoints and fields:
https://elevenlabs.io/docs/api-reference (text-to-speech, speech-to-text), read 2026-12-06.
"""

import logging
import random
import re
import time
from collections.abc import Callable, Iterator
from contextlib import AbstractContextManager, contextmanager

import httpx

from platform_api.services.voice.errors import (
    ApiFailure,
    VoiceInputError,
    VoiceServerError,
    VoiceUnavailableError,
    error_for,
    failure_of,
    is_retryable,
)
from platform_api.services.voice.pacing import Backoff, Slots
from platform_api.services.voice.types import (
    Receipt,
    Speech,
    SpeechStream,
    TranscribeOptions,
    Transcript,
    Word,
)
from platform_api.settings import ElevenLabsSettings

logger = logging.getLogger(__name__)

# The connection was never made, so ElevenLabs saw nothing: safe to retry.
_NOT_SENT = (httpx.ConnectError, httpx.ConnectTimeout, httpx.PoolTimeout)
_VOICE_ID = re.compile(r"[A-Za-z0-9_-]{1,64}")
_URL_SCHEMES = ("https://", "http://")
_MAX_SPEAKERS = 32

Build = Callable[[], httpx.Request]


def http_client_for(settings: ElevenLabsSettings, transport: httpx.BaseTransport) -> httpx.Client:
    """The HTTP client: base URL, the key header, timeouts. httpx's own retries stay off (0)."""
    return httpx.Client(
        base_url=settings.base_url,
        headers={"xi-api-key": settings.api_key.get_secret_value()},
        timeout=httpx.Timeout(settings.read_timeout_s, connect=settings.connect_timeout_s),
        transport=transport,
    )


class ElevenLabsVoice:
    """Thread-safe; share one per process (``get_voice``). The concurrency slots are per
    process: with N workers the account sees up to N times the configured limits."""

    def __init__(
        self,
        http: httpx.Client,
        settings: ElevenLabsSettings,
        *,
        sleep: Callable[[float], None] = time.sleep,
        rand: Callable[[], float] = random.random,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self._http = http
        self._settings = settings
        self._sleep = sleep
        self._clock = clock
        self._backoff = Backoff(settings.backoff_base_s, settings.backoff_cap_s, rand)
        self._tts = Slots("text-to-speech", settings.tts_concurrency, settings.slot_timeout_s)
        self._stt = Slots("speech-to-text", settings.stt_concurrency, settings.slot_timeout_s)

    def close(self) -> None:
        """Close the connection pool (app shutdown)."""
        self._http.close()

    # ── Text to speech ────────────────────────────────────────────────────────────────────

    def synthesize(self, text: str, *, voice_id: str) -> Speech:
        build = self._tts_request(text, voice_id, streaming=False)
        with self._exchange("tts", self._tts, build) as (response, receipt):
            audio = _read(response)
            return Speech(audio=audio, media_type=_media_type(response), receipt=receipt)

    def stream(self, text: str, *, voice_id: str) -> AbstractContextManager[SpeechStream]:
        """Input is checked on the call. Retries happen before the first byte only; a stream cut
        later raises ``VoiceUnavailableError(possible_charge=True)`` from the iterator."""
        return self._stream(self._tts_request(text, voice_id, streaming=True))

    @contextmanager
    def _stream(self, build: Build) -> Iterator[SpeechStream]:
        with self._exchange("tts-stream", self._tts, build) as (response, receipt):
            yield SpeechStream(chunks=_chunks(response), media_type=_media_type(response), receipt=receipt)

    def _tts_request(self, text: str, voice_id: str, *, streaming: bool) -> Build:
        if not text.strip():
            raise VoiceInputError("text is empty")
        if len(text) > self._settings.max_chars:
            raise VoiceInputError(f"text has {len(text)} characters; the cap is {self._settings.max_chars}")
        if not _VOICE_ID.fullmatch(voice_id):
            raise VoiceInputError("voice_id must be 1-64 letters, digits, '-' or '_'")
        path = f"/v1/text-to-speech/{voice_id}" + ("/stream" if streaming else "")
        body = {"text": text, "model_id": self._settings.tts_model, "language_code": self._settings.language_code}
        params = {"output_format": self._settings.output_format}
        return lambda: self._http.build_request("POST", path, params=params, json=body)

    # ── Speech to text ────────────────────────────────────────────────────────────────────

    def transcribe(
        self, audio: bytes, *, filename: str, options: TranscribeOptions = TranscribeOptions()
    ) -> Transcript:
        if not audio:
            raise VoiceInputError("audio is empty")
        return self._transcribe([*self._stt_fields(options), ("file", (filename, audio))])

    def transcribe_url(self, source_url: str, *, options: TranscribeOptions = TranscribeOptions()) -> Transcript:
        if not source_url.startswith(_URL_SCHEMES):
            raise VoiceInputError("source_url must be an http(s) URL")
        return self._transcribe([*self._stt_fields(options), ("source_url", (None, source_url))])

    def _stt_fields(self, options: TranscribeOptions) -> list[tuple[str, tuple[None, str]]]:
        fields = [
            ("model_id", self._settings.stt_model),
            ("language_code", self._settings.language_code),
            ("diarize", "true" if options.diarize else "false"),
            ("timestamps_granularity", "word"),
        ]
        if options.num_speakers is not None:
            if not 1 <= options.num_speakers <= _MAX_SPEAKERS:
                raise VoiceInputError(f"num_speakers must be 1-{_MAX_SPEAKERS}")
            fields.append(("num_speakers", str(options.num_speakers)))
        # (None, value): a plain multipart field; the endpoint takes multipart only.
        return [(name, (None, value)) for name, value in fields]

    def _transcribe(self, parts: list[tuple[str, tuple[str | None, bytes | str]]]) -> Transcript:
        def build() -> httpx.Request:
            return self._http.build_request("POST", "/v1/speech-to-text", files=parts)

        with self._exchange("stt", self._stt, build) as (response, receipt):
            _read(response)
            return _transcript(response, receipt)

    # ── The exchange: slot, send, retry, receipt ─────────────────────────────────────────

    @contextmanager
    def _exchange(self, op: str, slots: Slots, build: Build) -> Iterator[tuple[httpx.Response, Receipt]]:
        started = self._clock()
        with slots.hold():
            response, attempts = self._send(op, build)
            try:
                receipt = _receipt(response, attempts, self._clock() - started)
                logger.info(
                    "elevenlabs %s ok request_id=%s cost=%s concurrency=%s/%s attempts=%d elapsed=%.2fs",
                    op,
                    receipt.request_id,
                    receipt.character_cost,
                    receipt.concurrent_requests,
                    receipt.max_concurrent_requests,
                    receipt.attempts,
                    receipt.elapsed_s,
                )
                yield response, receipt
            finally:
                response.close()

    def _send(self, op: str, build: Build) -> tuple[httpx.Response, int]:
        attempts = self._settings.max_attempts
        for attempt in range(1, attempts + 1):
            try:
                response = self._http.send(build(), stream=True)
            except _NOT_SENT as exc:
                if attempt == attempts:
                    raise VoiceUnavailableError(f"ElevenLabs unreachable: {exc}", possible_charge=False) from exc
                self._pause(op, attempt, httpx.Headers(), type(exc).__name__)
                continue
            except httpx.TransportError as exc:
                logger.warning(
                    "elevenlabs %s failed after sending: %s (possible_duplicate_charge)", op, type(exc).__name__
                )
                raise VoiceUnavailableError(f"ElevenLabs failed mid-request: {exc}", possible_charge=True) from exc
            if response.is_success:
                return response, attempt
            failure = _failure(response)
            give_up = not is_retryable(failure) or self._backoff.asks_too_long(response.headers)
            if attempt == attempts or give_up:
                logger.warning(
                    "elevenlabs %s failed status=%d code=%s request_id=%s attempts=%d",
                    op,
                    failure.status,
                    failure.code,
                    failure.request_id,
                    attempt,
                )
                raise error_for(failure)
            self._pause(op, attempt, response.headers, failure.code)
        raise AssertionError("unreachable: the last attempt returns or raises")

    def _pause(self, op: str, attempt: int, headers: httpx.Headers, why: str) -> None:
        wait = self._backoff.delay(attempt, headers)
        logger.info("elevenlabs %s retry %d after %s in %.2fs", op, attempt, why, wait)
        self._sleep(wait)


def _failure(response: httpx.Response) -> ApiFailure:
    try:
        response.read()
    except httpx.TransportError:
        pass  # the status alone still classifies the failure; the body only adds detail
    finally:
        response.close()
    return failure_of(response)


def _read(response: httpx.Response) -> bytes:
    try:
        return response.read()
    except httpx.TransportError as exc:
        raise VoiceUnavailableError(f"ElevenLabs response cut: {exc}", possible_charge=True) from exc


def _chunks(response: httpx.Response) -> Iterator[bytes]:
    try:
        yield from response.iter_bytes()
    except httpx.TransportError as exc:
        raise VoiceUnavailableError(f"ElevenLabs stream cut: {exc}", possible_charge=True) from exc


def _media_type(response: httpx.Response) -> str:
    return str(response.headers.get("content-type", "application/octet-stream"))


def _int_header(response: httpx.Response, name: str) -> int | None:
    try:
        return int(response.headers[name])
    except (KeyError, ValueError):
        return None


def _receipt(response: httpx.Response, attempts: int, elapsed_s: float) -> Receipt:
    return Receipt(
        request_id=response.headers.get("request-id"),
        character_cost=_int_header(response, "character-cost"),
        concurrent_requests=_int_header(response, "current-concurrent-requests"),
        max_concurrent_requests=_int_header(response, "maximum-concurrent-requests"),
        attempts=attempts,
        elapsed_s=elapsed_s,
    )


def _transcript(response: httpx.Response, receipt: Receipt) -> Transcript:
    try:
        body = response.json()
        return Transcript(
            text=str(body["text"]),
            language_code=str(body["language_code"]),
            language_probability=float(body["language_probability"]),
            words=tuple(_word(w) for w in body.get("words") or []),
            transcription_id=body.get("transcription_id"),
            receipt=receipt,
        )
    except (ValueError, KeyError, TypeError, AttributeError) as exc:
        raise VoiceServerError(
            ApiFailure(
                status=response.status_code,
                type="unexpected_response",
                code="unexpected_response",
                message=f"unreadable transcript: {exc!r}",
                request_id=receipt.request_id,
                param=None,
            )
        ) from exc


def _word(raw: dict[str, object]) -> Word:
    speaker = raw.get("speaker_id")
    return Word(
        text=str(raw["text"]),
        start_s=float(str(raw["start"])),
        end_s=float(str(raw["end"])),
        kind=str(raw.get("type", "word")),
        speaker_id=speaker if isinstance(speaker, str) else None,
    )
