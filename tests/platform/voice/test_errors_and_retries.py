"""How ElevenLabs errors become voice errors, which ones are retried, how long we wait, and the
concurrency limit. The rule under test: retry only what provably did no work."""

import threading

import httpx
import pytest

from platform_api.services.voice import (
    VoiceApiError,
    VoiceAuthError,
    VoiceBusyError,
    VoiceOutOfCreditsError,
    VoiceRateLimitedError,
    VoiceRejectedError,
    VoiceServerError,
    VoiceUnavailableError,
)
from platform_api.services.voice.pacing import Backoff, Slots
from tests.platform.voice.fake import FakeElevenLabs, Reply, error_body, rig


@pytest.mark.parametrize(
    ("reply", "error", "code"),
    [
        (Reply(401, json=error_body("authentication_error", "invalid_api_key")), VoiceAuthError, "invalid_api_key"),
        (
            Reply(403, json=error_body("authorization_error", "missing_permissions")),
            VoiceAuthError,
            "missing_permissions",
        ),
        (
            Reply(402, json=error_body("payment_required", "insufficient_credits")),
            VoiceOutOfCreditsError,
            "insufficient_credits",
        ),
        (Reply(400, json=error_body("validation_error", "text_too_long")), VoiceRejectedError, "text_too_long"),
        (Reply(404, json=error_body("not_found", "voice_not_found")), VoiceRejectedError, "voice_not_found"),
        (Reply(409, json=error_body("conflict", "conflict")), VoiceRejectedError, "conflict"),
        (Reply(500, json=error_body("internal_error", "internal_error")), VoiceServerError, "internal_error"),
        (Reply(502, content=b"<html>Bad gateway</html>"), VoiceServerError, "unknown"),
        (Reply(429, json=error_body("rate_limit_error", "some_new_limit")), VoiceRateLimitedError, "some_new_limit"),
    ],
)
def test_an_error_that_a_retry_cannot_fix_is_raised_after_one_request(
    reply: Reply, error: type[VoiceApiError], code: str
) -> None:
    r = rig(FakeElevenLabs().then(reply))
    with pytest.raises(VoiceApiError) as raised:
        r.voice.synthesize("Hola", voice_id="v")
    assert type(raised.value) is error
    assert len(r.fake.requests) == 1
    assert r.sleeps == []
    failure = raised.value.failure
    assert (failure.status, failure.code) == (reply.status, code)


def test_the_error_carries_request_id_param_and_message() -> None:
    body = error_body("validation_error", "invalid_parameters", request_id="req-42", param="voice_settings")
    r = rig(FakeElevenLabs().then(Reply(400, json=body)))
    with pytest.raises(VoiceRejectedError) as raised:
        r.voice.synthesize("Hola", voice_id="v")
    failure = raised.value.failure
    assert (failure.request_id, failure.param, failure.type) == ("req-42", "voice_settings", "validation_error")
    assert "invalid_parameters happened" in str(raised.value)


def test_a_422_in_fastapi_shape_is_rejected_with_the_field_named() -> None:
    body = {"detail": [{"loc": ["body", "text"], "msg": "field required", "type": "missing"}]}
    r = rig(FakeElevenLabs().then(Reply(422, json=body, headers={"request-id": "req-h"})))
    with pytest.raises(VoiceRejectedError) as raised:
        r.voice.synthesize("Hola", voice_id="v")
    failure = raised.value.failure
    assert failure.message == "body.text: field required"
    assert failure.request_id == "req-h"


def test_a_server_error_after_sending_may_have_been_billed_but_503_was_not() -> None:
    r = rig(FakeElevenLabs().then(Reply(500)), max_attempts=1)
    with pytest.raises(VoiceServerError) as raised:
        r.voice.synthesize("Hola", voice_id="v")
    assert raised.value.possible_charge is True

    r = rig(FakeElevenLabs().then(Reply(503)), max_attempts=1)
    with pytest.raises(VoiceServerError) as raised:
        r.voice.synthesize("Hola", voice_id="v")
    assert raised.value.possible_charge is False


@pytest.mark.parametrize(
    "refusal",
    [
        Reply(429, json=error_body("rate_limit_error", "rate_limit_exceeded")),
        Reply(429, json=error_body("rate_limit_error", "concurrent_limit_exceeded")),
        Reply(429, json=error_body("rate_limit_error", "system_busy")),
        Reply(503, json=error_body("service_unavailable", "service_unavailable")),
    ],
)
def test_a_refusal_before_work_is_retried_until_it_succeeds(refusal: Reply) -> None:
    r = rig(FakeElevenLabs().then(refusal).then(Reply(content=b"audio")))
    speech = r.voice.synthesize("Hola", voice_id="v")
    assert speech.audio == b"audio"
    assert speech.receipt.attempts == 2
    assert len(r.sleeps) == 1


def test_retries_stop_at_max_attempts_and_raise_busy() -> None:
    busy = Reply(429, json=error_body("rate_limit_error", "system_busy"))
    r = rig(FakeElevenLabs().then(busy).then(busy).then(busy), max_attempts=3)
    with pytest.raises(VoiceBusyError):
        r.voice.synthesize("Hola", voice_id="v")
    assert len(r.fake.requests) == 3
    assert len(r.sleeps) == 2


@pytest.mark.parametrize("never_sent", [httpx.ConnectError, httpx.ConnectTimeout, httpx.PoolTimeout])
def test_a_connection_never_made_is_retried(never_sent: type[httpx.TransportError]) -> None:
    r = rig(FakeElevenLabs().then(never_sent).then(Reply(content=b"audio")))
    assert r.voice.synthesize("Hola", voice_id="v").receipt.attempts == 2


def test_a_connection_never_made_gives_up_without_a_possible_charge() -> None:
    r = rig(FakeElevenLabs().then(httpx.ConnectError).then(httpx.ConnectError), max_attempts=2)
    with pytest.raises(VoiceUnavailableError) as raised:
        r.voice.synthesize("Hola", voice_id="v")
    assert raised.value.possible_charge is False


@pytest.mark.parametrize(
    "after_sending", [httpx.ReadTimeout, httpx.WriteTimeout, httpx.RemoteProtocolError, httpx.ReadError]
)
def test_a_failure_after_sending_is_never_retried(after_sending: type[httpx.TransportError]) -> None:
    r = rig(FakeElevenLabs().then(after_sending))
    with pytest.raises(VoiceUnavailableError) as raised:
        r.voice.synthesize("Hola", voice_id="v")
    assert raised.value.possible_charge is True
    assert len(r.fake.requests) == 1


def test_a_multipart_upload_is_rebuilt_for_the_retry() -> None:
    busy = Reply(429, json=error_body("rate_limit_error", "rate_limit_exceeded"))
    transcript = {"language_code": "es", "language_probability": 1.0, "text": "ok"}
    r = rig(FakeElevenLabs().then(busy).then(Reply(json=transcript)))
    assert r.voice.transcribe(b"RIFFaudio", filename="a.wav").text == "ok"
    first, second = r.fake.requests
    assert b"RIFFaudio" in first.content
    assert b"RIFFaudio" in second.content


# ── Backoff ──────────────────────────────────────────────────────────────────────────────


def test_backoff_is_full_jitter_exponential_and_capped() -> None:
    top = Backoff(base_s=0.5, cap_s=8.0, rand=lambda: 1.0)
    assert [top.delay(n, httpx.Headers()) for n in range(1, 7)] == [0.5, 1.0, 2.0, 4.0, 8.0, 8.0]
    bottom = Backoff(base_s=0.5, cap_s=8.0, rand=lambda: 0.0)
    assert bottom.delay(3, httpx.Headers()) == 0.0


@pytest.mark.parametrize(
    ("headers", "wait"),
    [
        ({"retry-after-ms": "1500"}, 1.5),
        ({"retry-after": "3"}, 3.0),
        ({"retry-after": "60"}, 8.0),  # capped
        ({"retry-after": "Wed, 21 Oct 2026 07:28:00 GMT"}, 0.0),  # a date: ignored
        ({"retry-after": "-5"}, 0.0),
    ],
)
def test_retry_after_headers_set_a_floor_under_the_cap(headers: dict[str, str], wait: float) -> None:
    backoff = Backoff(base_s=0.5, cap_s=8.0, rand=lambda: 0.0)
    assert backoff.delay(1, httpx.Headers(headers)) == wait


def test_the_retry_waits_what_the_backoff_says() -> None:
    busy = Reply(429, json=error_body("rate_limit_error", "rate_limit_exceeded"), headers={"retry-after-ms": "2500"})
    r = rig(FakeElevenLabs().then(busy).then(Reply(content=b"a")), rand=lambda: 0.0)
    r.voice.synthesize("Hola", voice_id="v")
    assert r.sleeps == [2.5]


# ── Concurrency slots ────────────────────────────────────────────────────────────────────


def test_a_full_pool_raises_busy_after_the_wait_instead_of_blocking() -> None:
    slots = Slots("text-to-speech", size=1, timeout_s=0.01)
    with slots.hold(), pytest.raises(VoiceBusyError, match="text-to-speech"), slots.hold():
        pass


def test_a_slot_is_released_when_the_call_fails() -> None:
    slots = Slots("speech-to-text", size=1, timeout_s=0.01)
    with pytest.raises(RuntimeError), slots.hold():
        raise RuntimeError("boom")
    with slots.hold():
        pass  # acquired again: the failed call gave its slot back


def test_a_failed_call_gives_its_slot_back_through_the_client() -> None:
    r = rig(
        FakeElevenLabs().then(Reply(400, json=error_body("validation_error", "x"))).then(Reply(content=b"a")),
        tts_concurrency=1,
        slot_timeout_s=0.01,
    )
    with pytest.raises(VoiceRejectedError):
        r.voice.synthesize("Hola", voice_id="v")
    assert r.voice.synthesize("Hola", voice_id="v").audio == b"a"


def test_text_and_speech_pools_are_separate() -> None:
    transcript = {"language_code": "es", "language_probability": 1.0, "text": "ok"}
    r = rig(
        FakeElevenLabs().then(Reply(content=b"long audio")).then(Reply(json=transcript)),
        tts_concurrency=1,
        slot_timeout_s=0.01,
    )
    streaming, release = threading.Event(), threading.Event()

    def stream_and_hold() -> None:
        with r.voice.stream("Hola", voice_id="v"):  # holds the only text-to-speech slot
            streaming.set()
            release.wait(5)

    holder = threading.Thread(target=stream_and_hold)
    holder.start()
    try:
        assert streaming.wait(5)
        with pytest.raises(VoiceBusyError):
            r.voice.synthesize("Hola", voice_id="v")
        assert r.voice.transcribe(b"a", filename="a.wav").text == "ok"
    finally:
        release.set()
        holder.join()
    assert len(r.fake.requests) == 2  # the refused synthesis never reached ElevenLabs


@pytest.mark.parametrize(
    ("reply", "error"),
    [
        (Reply(400, json=error_body("payment_required", "anything")), VoiceOutOfCreditsError),
        (Reply(401, json=error_body("authentication_error", "insufficient_credits")), VoiceOutOfCreditsError),
        # The account has credits; the plan cannot use this voice (seen live, 2026-12-06).
        (Reply(402, json=error_body("payment_required", "paid_plan_required")), VoiceRejectedError),
        (Reply(400, json=error_body("rate_limit_error", "rate_limit_exceeded")), VoiceRateLimitedError),
        (Reply(418, json=error_body("brand_new_type", "x")), VoiceRejectedError),  # unknown type: by status
    ],
)
def test_the_documented_type_and_code_decide_before_the_status(reply: Reply, error: type[VoiceApiError]) -> None:
    r = rig(FakeElevenLabs().then(reply), max_attempts=1)
    with pytest.raises(VoiceApiError) as raised:
        r.voice.synthesize("Hola", voice_id="v")
    assert type(raised.value) is error


def test_a_retry_after_longer_than_the_cap_gives_up_at_once() -> None:
    busy = Reply(429, json=error_body("rate_limit_error", "rate_limit_exceeded"), headers={"retry-after": "60"})
    r = rig(FakeElevenLabs().then(busy), backoff_cap_s=8.0)
    with pytest.raises(VoiceBusyError):
        r.voice.synthesize("Hola", voice_id="v")
    assert len(r.fake.requests) == 1
    assert r.sleeps == []
