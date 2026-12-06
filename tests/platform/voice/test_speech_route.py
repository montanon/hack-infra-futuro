"""POST /api/voice/speech on the real app: only the voice client (over a fake ElevenLabs) and the
authenticator are swapped. No database, no network."""

import json
from collections.abc import Iterator

import httpx
import pytest
from fastapi.testclient import TestClient

from platform_api.api.auth import get_authenticator
from platform_api.main import create_app
from platform_api.services.auth import AuthDisabled, DevAuthenticator
from platform_api.services.voice import DisabledVoice, Voice, get_voice
from tests.platform.voice.fake import FakeElevenLabs, Reply, error_body, rig

PATH = "/api/voice/speech"
SPEECH = {"text": "Hola, mundo", "voice_id": "voice_123"}
AUDIO_HEADERS = {"content-type": "audio/mpeg", "request-id": "req-1", "character-cost": "11"}


def app_client(voice: Voice, *, signed_in: bool = True) -> TestClient:
    app = create_app(worker=False)
    app.dependency_overrides[get_voice] = lambda: voice
    authenticator = DevAuthenticator(email="dev@localhost") if signed_in else AuthDisabled()
    app.dependency_overrides[get_authenticator] = lambda: authenticator
    return TestClient(app)


@pytest.fixture
def fake() -> FakeElevenLabs:
    return FakeElevenLabs()


def test_a_signed_in_caller_gets_the_audio_streamed_with_its_receipt(fake: FakeElevenLabs) -> None:
    r = rig(fake.then(Reply(content=b"ID3audio-bytes", headers=AUDIO_HEADERS)))
    with app_client(r.voice) as client:
        response = client.post(PATH, json=SPEECH)

    assert response.status_code == 200
    assert response.content == b"ID3audio-bytes"
    assert response.headers["content-type"] == "audio/mpeg"
    assert response.headers["x-voice-request-id"] == "req-1"
    assert response.headers["x-voice-character-cost"] == "11"
    (sent,) = fake.requests
    assert sent.url.path == "/v1/text-to-speech/voice_123/stream"
    assert json.loads(sent.content)["text"] == "Hola, mundo"


def test_receipt_headers_are_left_out_when_elevenlabs_sends_none(fake: FakeElevenLabs) -> None:
    r = rig(fake.then(Reply(content=b"a", headers={"content-type": "audio/mpeg"})))
    with app_client(r.voice) as client:
        response = client.post(PATH, json=SPEECH)
    assert response.status_code == 200
    assert "x-voice-request-id" not in response.headers
    assert "x-voice-character-cost" not in response.headers


def test_nobody_signed_in_reaches_elevenlabs(fake: FakeElevenLabs) -> None:
    r = rig(fake)
    with app_client(r.voice, signed_in=False) as client:
        response = client.post(PATH, json=SPEECH)
    assert response.status_code == 503  # auth not configured: the app fails closed
    assert fake.requests == []


@pytest.mark.parametrize(
    "body",
    [
        {"text": "", "voice_id": "v"},
        {"text": "Hola", "voice_id": ""},
        {"text": "Hola", "voice_id": "../../v1/user"},
        {"text": "Hola"},
    ],
)
def test_a_malformed_request_is_422_before_elevenlabs(fake: FakeElevenLabs, body: dict[str, str]) -> None:
    r = rig(fake)
    with app_client(r.voice) as client:
        assert client.post(PATH, json=body).status_code == 422
    assert fake.requests == []


def test_text_over_the_cap_is_422_before_elevenlabs(fake: FakeElevenLabs) -> None:
    r = rig(fake, max_chars=10)
    with app_client(r.voice) as client:
        response = client.post(PATH, json={"text": "x" * 11, "voice_id": "v"})
    assert response.status_code == 422
    assert "cap is 10" in response.json()["detail"]
    assert fake.requests == []


def test_voice_not_configured_is_503() -> None:
    with app_client(DisabledVoice()) as client:
        response = client.post(PATH, json=SPEECH)
    assert response.status_code == 503
    assert "ELEVENLABS_API_KEY" in response.json()["detail"]


BUSY = Reply(429, json=error_body("rate_limit_error", "system_busy"))
DOWN = Reply(503, json=error_body("service_unavailable", "service_unavailable"))


@pytest.mark.parametrize(
    ("replies", "code"),
    [
        ([Reply(404, json=error_body("not_found", "voice_not_found"))], 422),
        ([Reply(402, json=error_body("payment_required", "paid_plan_required"))], 422),
        ([BUSY, BUSY, BUSY], 503),
        ([DOWN, DOWN, DOWN], 503),
        ([httpx.ConnectError, httpx.ConnectError, httpx.ConnectError], 503),
        ([httpx.ReadTimeout], 503),
        ([Reply(500, json=error_body("internal_error", "internal_error"))], 502),
    ],
)
def test_elevenlabs_failures_get_their_status(
    fake: FakeElevenLabs, replies: list[Reply | type[httpx.TransportError]], code: int
) -> None:
    for reply in replies:
        fake.then(reply)
    r = rig(fake)
    with app_client(r.voice) as client:
        assert client.post(PATH, json=SPEECH).status_code == code


@pytest.mark.parametrize(
    "reply",
    [
        Reply(401, json=error_body("authentication_error", "invalid_api_key")),
        Reply(402, json=error_body("payment_required", "insufficient_credits")),
    ],
)
def test_our_key_or_credits_failing_is_502_without_details(fake: FakeElevenLabs, reply: Reply) -> None:
    r = rig(fake.then(reply))
    with app_client(r.voice) as client:
        response = client.post(PATH, json=SPEECH)
    assert response.status_code == 502
    assert response.json() == {"detail": "the voice service is unavailable"}


class _CutAtOnce(httpx.SyncByteStream):
    """The connection drops before the first byte."""

    def __iter__(self) -> Iterator[bytes]:
        return self

    def __next__(self) -> bytes:
        raise httpx.ReadError("connection reset")


def test_a_stream_cut_before_any_audio_is_503(fake: FakeElevenLabs) -> None:
    r = rig(fake.then(lambda _: httpx.Response(200, stream=_CutAtOnce())))
    with app_client(r.voice) as client:
        assert client.post(PATH, json=SPEECH).status_code == 503


def test_each_request_gives_its_slot_back(fake: FakeElevenLabs) -> None:
    r = rig(fake.then(Reply(content=b"a")).then(Reply(content=b"b")), tts_concurrency=1, slot_timeout_s=0.01)
    with app_client(r.voice) as client:
        assert client.post(PATH, json=SPEECH).content == b"a"
        assert client.post(PATH, json=SPEECH).content == b"b"
