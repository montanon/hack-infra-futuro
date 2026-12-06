"""What a voice call returns, and the interface both the real and the disabled client satisfy."""

from collections.abc import Iterator
from contextlib import AbstractContextManager
from dataclasses import dataclass
from typing import Protocol


@dataclass(frozen=True)
class Receipt:
    """What one call cost and how it went. The header-derived fields are absent when
    ElevenLabs does not send that header for the endpoint."""

    request_id: str | None
    character_cost: int | None
    concurrent_requests: int | None
    max_concurrent_requests: int | None
    attempts: int
    elapsed_s: float


@dataclass(frozen=True)
class Speech:
    audio: bytes
    media_type: str
    receipt: Receipt


@dataclass(frozen=True)
class SpeechStream:
    """Audio as it arrives. Read ``chunks`` inside the ``with`` block that produced it."""

    chunks: Iterator[bytes]
    media_type: str
    receipt: Receipt


@dataclass(frozen=True)
class Word:
    text: str
    start_s: float
    end_s: float
    kind: str  # "word", "spacing" or "audio_event"
    speaker_id: str | None  # only with diarize=True


@dataclass(frozen=True)
class Transcript:
    text: str
    language_code: str
    language_probability: float
    words: tuple[Word, ...]
    transcription_id: str | None  # nullable in the API's own schema
    receipt: Receipt


@dataclass(frozen=True)
class TranscribeOptions:
    diarize: bool = False
    num_speakers: int | None = None  # unknown: ElevenLabs infers it (max 32)


class Voice(Protocol):
    def synthesize(self, text: str, *, voice_id: str) -> Speech: ...

    def stream(self, text: str, *, voice_id: str) -> AbstractContextManager[SpeechStream]: ...

    def transcribe(self, audio: bytes, *, filename: str, options: TranscribeOptions = ...) -> Transcript: ...

    def transcribe_url(self, source_url: str, *, options: TranscribeOptions = ...) -> Transcript: ...
