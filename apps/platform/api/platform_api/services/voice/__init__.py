"""Voice: text-to-speech and speech-to-text through ElevenLabs.

Services call ``get_voice()`` and depend on the ``Voice`` interface. With no key configured it
returns ``DisabledVoice``, whose every call raises ``VoiceNotConfiguredError``: the app starts and
runs without ElevenLabs, and a route can map that error to 503.
"""

import threading
from contextlib import AbstractContextManager
from functools import lru_cache

import httpx

from platform_api.services.voice.client import ElevenLabsVoice, http_client_for
from platform_api.services.voice.errors import (
    ApiFailure,
    VoiceApiError,
    VoiceAuthError,
    VoiceBusyError,
    VoiceError,
    VoiceInputError,
    VoiceNotConfiguredError,
    VoiceOutOfCreditsError,
    VoiceRateLimitedError,
    VoiceRejectedError,
    VoiceServerError,
    VoiceUnavailableError,
)
from platform_api.services.voice.types import (
    Receipt,
    Speech,
    SpeechStream,
    TranscribeOptions,
    Transcript,
    Voice,
    Word,
)
from platform_api.settings import ElevenLabsSettings, get_elevenlabs_settings

__all__ = [
    "ApiFailure",
    "DisabledVoice",
    "ElevenLabsVoice",
    "Receipt",
    "Speech",
    "SpeechStream",
    "TranscribeOptions",
    "Transcript",
    "Voice",
    "VoiceApiError",
    "VoiceAuthError",
    "VoiceBusyError",
    "VoiceError",
    "VoiceInputError",
    "VoiceNotConfiguredError",
    "VoiceOutOfCreditsError",
    "VoiceRateLimitedError",
    "VoiceRejectedError",
    "VoiceServerError",
    "VoiceUnavailableError",
    "Word",
    "get_voice",
    "http_client_for",
    "voice_from_settings",
]

_NOT_CONFIGURED = "ElevenLabs is not configured: set ELEVENLABS_API_KEY"


class DisabledVoice:
    """Voice with no key: every call raises ``VoiceNotConfiguredError``."""

    def synthesize(self, text: str, *, voice_id: str) -> Speech:
        del text, voice_id  # the Voice interface; nothing to do without a key
        raise VoiceNotConfiguredError(_NOT_CONFIGURED)

    def stream(self, text: str, *, voice_id: str) -> AbstractContextManager[SpeechStream]:
        del text, voice_id
        raise VoiceNotConfiguredError(_NOT_CONFIGURED)

    def transcribe(
        self, audio: bytes, *, filename: str, options: TranscribeOptions = TranscribeOptions()
    ) -> Transcript:
        del audio, filename, options
        raise VoiceNotConfiguredError(_NOT_CONFIGURED)

    def transcribe_url(self, source_url: str, *, options: TranscribeOptions = TranscribeOptions()) -> Transcript:
        del source_url, options
        raise VoiceNotConfiguredError(_NOT_CONFIGURED)


def voice_from_settings(settings: ElevenLabsSettings) -> Voice:
    if not settings.api_key.get_secret_value():
        return DisabledVoice()
    return ElevenLabsVoice(http_client_for(settings, httpx.HTTPTransport()), settings)


_creating = threading.Lock()


@lru_cache
def _voice() -> Voice:
    return voice_from_settings(get_elevenlabs_settings())


def get_voice() -> Voice:
    """The process-wide voice client (one connection pool, one set of concurrency slots).
    The lock keeps two first calls from building two clients, which would double the limits."""
    with _creating:
        return _voice()
