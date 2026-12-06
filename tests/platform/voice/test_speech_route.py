"""POST /api/voice/speech on the real app: only the voice client (over a fake ElevenLabs) and the
authenticator are swapped. No database, no network."""

import json
from collections.abc import Iterator

import anyio
import anyio.from_thread
import anyio.lowlevel
import httpx
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from starlette.requests import ClientDisconnect

from platform_api.api.auth import get_authenticator
from platform_api.main import create_app
from platform_api.services.auth import (
    AuthDisabled,
    Authenticator,
    Caller,
    DevAuthenticator,
    DisabledPublicConfig,
    MissingTokenError,
)
from platform_api.services.voice import DisabledVoice, Voice, get_voice
from tests.platform.voice.fake import FakeElevenLabs, Reply, error_body, rig

PATH = "/api/voice/speech"
SPEECH = {"text": "Hola, mundo", "voice_id": "voice_123"}
AUDIO_HEADERS = {"content-type": "audio/mpeg", "request-id": "req-1", "character-cost": "11"}


class _RequiresToken:
    """Signs nobody in without a bearer token, as Cognito mode does."""

    def authenticate(self, token: str | None) -> Caller:
        del token
        raise MissingTokenError("sign in first")

    def public_config(self) -> DisabledPublicConfig:
        return DisabledPublicConfig()


def voice_app(voice: Voice, authenticator: Authenticator | None = None) -> FastAPI:
    app = create_app(worker=False)
    app.dependency_overrides[get_voice] = lambda: voice
    chosen = authenticator or DevAuthenticator(email="dev@localhost")
    app.dependency_overrides[get_authenticator] = lambda: chosen
    return app


def app_client(voice: Voice, *, signed_in: bool = True, raise_server_exceptions: bool = True) -> TestClient:
    app = voice_app(voice, None if signed_in else AuthDisabled())
    return TestClient(app, raise_server_exceptions=raise_server_exceptions)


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


def test_no_token_is_401_and_never_reaches_elevenlabs(fake: FakeElevenLabs) -> None:
    r = rig(fake)
    with TestClient(voice_app(r.voice, _RequiresToken())) as client:
        response = client.post(PATH, json=SPEECH)
    assert response.status_code == 401
    assert fake.requests == []


def test_all_slots_taken_is_503_before_elevenlabs(fake: FakeElevenLabs) -> None:
    r = rig(fake.then(Reply(content=b"held")), tts_concurrency=1, slot_timeout_s=0.01)
    with r.voice.stream("Hola", voice_id="v"), app_client(r.voice) as client:  # holds the only slot
        response = client.post(PATH, json=SPEECH)
    assert response.status_code == 503
    assert "try again" in response.json()["detail"]
    assert len(fake.requests) == 1  # only the held stream reached ElevenLabs


def test_no_audio_at_all_is_502(fake: FakeElevenLabs) -> None:
    r = rig(fake.then(Reply(content=b"")).then(Reply(content=b"ok")), tts_concurrency=1, slot_timeout_s=0.01)
    with app_client(r.voice) as client:
        response = client.post(PATH, json=SPEECH)
        assert response.status_code == 502
        assert client.post(PATH, json=SPEECH).content == b"ok"  # the failed call gave its slot back


def test_a_refused_voice_tells_the_caller_why_but_a_refused_setting_of_ours_does_not(fake: FakeElevenLabs) -> None:
    theirs = error_body("validation_error", "invalid_parameters", param="voice_id")
    ours = error_body("validation_error", "invalid_parameters", param="output_format")
    r = rig(fake.then(Reply(400, json=theirs)).then(Reply(400, json=ours)))
    with app_client(r.voice) as client:
        caller_fault = client.post(PATH, json=SPEECH)
        our_fault = client.post(PATH, json=SPEECH)
    assert caller_fault.status_code == 422
    assert "invalid_parameters happened" in caller_fault.json()["detail"]
    assert our_fault.status_code == 502
    assert our_fault.json() == {"detail": "the voice service is unavailable"}


def test_a_server_error_does_not_pass_elevenlabs_text_through(fake: FakeElevenLabs) -> None:
    r = rig(fake.then(Reply(500, json=error_body("internal_error", "internal_error"))))
    with app_client(r.voice) as client:
        response = client.post(PATH, json=SPEECH)
    assert response.json() == {"detail": "the voice service failed"}


class _FirstThenCut(httpx.SyncByteStream):
    def __iter__(self) -> Iterator[bytes]:
        yield b"first"
        raise httpx.ReadError("connection reset")


def test_a_stream_cut_after_the_first_chunk_gives_the_slot_back(fake: FakeElevenLabs) -> None:
    r = rig(
        fake.then(lambda _: httpx.Response(200, stream=_FirstThenCut())).then(Reply(content=b"ok")),
        tts_concurrency=1,
        slot_timeout_s=0.01,
    )
    with app_client(r.voice, raise_server_exceptions=False) as client:
        client.post(PATH, json=SPEECH)  # headers already sent: the cut ends the body early
        assert client.post(PATH, json=SPEECH).content == b"ok"


def test_the_receipt_headers_are_readable_from_the_web_origin(fake: FakeElevenLabs) -> None:
    r = rig(fake.then(Reply(content=b"a", headers=AUDIO_HEADERS)))
    with app_client(r.voice) as client:
        response = client.post(PATH, json=SPEECH, headers={"Origin": "http://localhost:5173"})
    exposed = response.headers["access-control-expose-headers"].lower()
    assert "x-voice-request-id" in exposed
    assert "x-voice-character-cost" in exposed


def test_text_far_over_any_cap_is_refused_by_the_schema(fake: FakeElevenLabs) -> None:
    r = rig(fake, max_chars=1_000_000)
    with app_client(r.voice) as client:
        response = client.post(PATH, json={"text": "x" * 100_001, "voice_id": "v"})
    assert response.status_code == 422
    assert fake.requests == []


# ── A listener who leaves mid-stream ─────────────────────────────────────────────────────


class _Chunks(httpx.SyncByteStream):
    """Audio in many small chunks, all ready: more than the listener stays for."""

    def __iter__(self) -> Iterator[bytes]:
        for _ in range(50):
            yield b"chunk"


def _leave_after_first_chunk(app: FastAPI, *, spec_version: str) -> None:
    """Drive the ASGI app: post the request, and leave once the first audio chunk arrives.
    ASGI 2.3 servers report it with an ``http.disconnect`` message; 2.4 ones by failing the send."""
    body = json.dumps(SPEECH).encode()
    scope: dict[str, object] = {
        "type": "http",
        "asgi": {"version": "3.0", "spec_version": spec_version},
        "http_version": "1.1",
        "method": "POST",
        "scheme": "http",
        "path": PATH,
        "raw_path": PATH.encode(),
        "query_string": b"",
        "root_path": "",
        "headers": [(b"content-type", b"application/json"), (b"content-length", str(len(body)).encode())],
        "client": ("testclient", 50000),
        "server": ("testserver", 80),
    }

    async def run() -> None:
        first_chunk = anyio.Event()
        requested = False

        async def receive() -> dict[str, object]:
            nonlocal requested
            if not requested:
                requested = True
                return {"type": "http.request", "body": body, "more_body": False}
            await first_chunk.wait()
            return {"type": "http.disconnect"}

        async def send(message: dict[str, object]) -> None:
            if message["type"] == "http.response.body" and message.get("body"):
                if first_chunk.is_set() and spec_version >= "2.4":
                    raise OSError("the client went away")
                first_chunk.set()
                await anyio.lowlevel.checkpoint()  # let the disconnect be noticed before the next chunk

        with anyio.fail_after(10):
            await app(scope, receive, send)  # type: ignore[arg-type]  # plain dicts stand in for ASGI's TypedDicts

    # The blocking portal is how TestClient runs the app; it closes its event loop on exit.
    with anyio.from_thread.start_blocking_portal() as portal:
        if spec_version >= "2.4":
            with pytest.raises(ClientDisconnect):
                portal.call(run)
        else:
            portal.call(run)


@pytest.mark.parametrize("spec_version", ["2.3", "2.4"])
def test_a_listener_who_leaves_mid_stream_gives_the_slot_back(spec_version: str) -> None:
    fake = FakeElevenLabs()
    fake.then(lambda _: httpx.Response(200, stream=_Chunks()))
    fake.then(Reply(content=b"next"))
    r = rig(fake, tts_concurrency=1, slot_timeout_s=0.01)

    _leave_after_first_chunk(voice_app(r.voice), spec_version=spec_version)

    assert r.voice.synthesize("Hola", voice_id="v").audio == b"next"  # the only slot is free again
