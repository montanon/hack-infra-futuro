"""Text to speech: the request ElevenLabs receives, the audio and receipt we return, and what is
refused before any request is made."""

import json
from collections.abc import Iterator

import httpx
import pytest

from platform_api.services.voice import VoiceInputError, VoiceUnavailableError
from tests.platform.voice.fake import TEST_KEY, FakeElevenLabs, Reply, error_body, rig

RECEIPT_HEADERS = {
    "content-type": "audio/mpeg",
    "request-id": "req-1",
    "character-cost": "11",
    "current-concurrent-requests": "1",
    "maximum-concurrent-requests": "5",
}


def test_synthesize_posts_text_model_and_language_and_returns_audio_with_its_receipt() -> None:
    r = rig(FakeElevenLabs().then(Reply(content=b"ID3audio", headers=RECEIPT_HEADERS)))

    speech = r.voice.synthesize("Hola, mundo", voice_id="voice_123")

    (request,) = r.fake.requests
    assert request.method == "POST"
    assert request.url.path == "/v1/text-to-speech/voice_123"
    assert request.url.params["output_format"] == "mp3_44100_128"
    assert request.headers["xi-api-key"] == TEST_KEY
    assert json.loads(request.content) == {
        "text": "Hola, mundo",
        "model_id": "eleven_flash_v2_5",
        "language_code": "es",
    }
    assert speech.audio == b"ID3audio"
    assert speech.media_type == "audio/mpeg"
    receipt = speech.receipt
    assert (receipt.request_id, receipt.character_cost, receipt.attempts) == ("req-1", 11, 1)
    assert (receipt.concurrent_requests, receipt.max_concurrent_requests) == (1, 5)


def test_a_receipt_without_the_headers_says_so() -> None:
    r = rig(FakeElevenLabs().then(Reply(content=b"a")))
    receipt = r.voice.synthesize("Hola", voice_id="v").receipt
    assert (receipt.request_id, receipt.character_cost, receipt.concurrent_requests) == (None, None, None)


def test_the_model_language_format_and_base_url_come_from_settings() -> None:
    r = rig(
        FakeElevenLabs().then(Reply(content=b"a")),
        tts_model="eleven_multilingual_v2",
        language_code="en",
        output_format="pcm_16000",
        base_url="https://api.eu.residency.elevenlabs.io",
    )
    r.voice.synthesize("Hi", voice_id="v")
    (request,) = r.fake.requests
    assert request.url.host == "api.eu.residency.elevenlabs.io"
    assert request.url.params["output_format"] == "pcm_16000"
    assert json.loads(request.content)["model_id"] == "eleven_multilingual_v2"
    assert json.loads(request.content)["language_code"] == "en"


@pytest.mark.parametrize(
    ("text", "voice_id", "why"),
    [
        ("", "v", "empty"),
        ("   \n", "v", "empty"),
        ("x" * 101, "v", "cap is 100"),
        ("Hola", "../../v1/user", "voice_id"),
        ("Hola", "", "voice_id"),
    ],
)
def test_bad_input_is_refused_before_any_request(text: str, voice_id: str, why: str) -> None:
    r = rig(FakeElevenLabs(), max_chars=100)
    with pytest.raises(VoiceInputError, match=why):
        r.voice.synthesize(text, voice_id=voice_id)
    with pytest.raises(VoiceInputError, match=why):
        r.voice.stream(text, voice_id=voice_id)
    assert r.fake.requests == []


def test_text_at_the_cap_is_sent() -> None:
    r = rig(FakeElevenLabs().then(Reply(content=b"a")), max_chars=100)
    r.voice.synthesize("x" * 100, voice_id="v")
    assert len(r.fake.requests) == 1


def test_stream_uses_the_stream_endpoint_and_yields_the_audio() -> None:
    r = rig(FakeElevenLabs().then(Reply(content=b"chunk-1chunk-2", headers=RECEIPT_HEADERS)))

    with r.voice.stream("Hola", voice_id="v") as speech:
        audio = b"".join(speech.chunks)

    assert r.fake.requests[0].url.path == "/v1/text-to-speech/v/stream"
    assert audio == b"chunk-1chunk-2"
    assert speech.receipt.request_id == "req-1"


class _CutStream(httpx.SyncByteStream):
    """Sends one chunk, then the connection drops."""

    def __iter__(self) -> Iterator[bytes]:
        yield b"first"
        raise httpx.ReadError("connection reset")


def test_a_stream_cut_midway_raises_unavailable_with_a_possible_charge() -> None:
    r = rig(FakeElevenLabs().then(lambda _: httpx.Response(200, stream=_CutStream())))
    with r.voice.stream("Hola", voice_id="v") as speech:
        chunks = iter(speech.chunks)
        assert next(chunks) == b"first"
        with pytest.raises(VoiceUnavailableError) as raised:
            next(chunks)
    assert raised.value.possible_charge is True
    assert len(r.fake.requests) == 1


def test_a_stream_refused_before_the_first_byte_is_retried() -> None:
    busy = Reply(429, json=error_body("rate_limit_error", "system_busy"))
    r = rig(FakeElevenLabs().then(busy).then(Reply(content=b"audio")))
    with r.voice.stream("Hola", voice_id="v") as speech:
        assert b"".join(speech.chunks) == b"audio"
    assert speech.receipt.attempts == 2


def test_leaving_a_stream_early_or_by_an_exception_gives_its_slot_back() -> None:
    r = rig(
        FakeElevenLabs().then(Reply(content=b"a")).then(Reply(content=b"b")).then(Reply(content=b"c")),
        tts_concurrency=1,
        slot_timeout_s=0.01,
    )
    with r.voice.stream("Hola", voice_id="v") as speech:
        next(iter(speech.chunks))  # read one chunk, then leave
    with pytest.raises(RuntimeError), r.voice.stream("Hola", voice_id="v"):
        raise RuntimeError("the caller failed")
    r.voice.stream("Hola", voice_id="v")  # built but never entered: holds nothing
    assert r.voice.synthesize("Hola", voice_id="v").audio == b"c"
