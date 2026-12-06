"""Settings and the factory: no key means a disabled voice; the key never shows in reprs."""

import logging
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor

import httpx
import pytest
from pydantic import SecretStr

import platform_api.services.voice as voice_module
from platform_api.services.voice import (
    DisabledVoice,
    ElevenLabsVoice,
    TranscribeOptions,
    VoiceAuthError,
    VoiceNotConfiguredError,
    get_voice,
    http_client_for,
    voice_from_settings,
)
from platform_api.settings import ElevenLabsSettings, get_elevenlabs_settings
from tests.platform.voice.fake import TEST_KEY, FakeElevenLabs, Reply, error_body, rig, settings


def test_no_key_gives_a_disabled_voice_whose_every_call_says_so() -> None:
    voice = voice_from_settings(ElevenLabsSettings())
    assert isinstance(voice, DisabledVoice)
    calls: list[Callable[[], object]] = [
        lambda: voice.synthesize("Hola", voice_id="v"),
        lambda: voice.stream("Hola", voice_id="v"),
        lambda: voice.transcribe(b"a", filename="a.wav", options=TranscribeOptions()),
        lambda: voice.transcribe_url("https://example.org/a.mp3"),
    ]
    for call in calls:
        with pytest.raises(VoiceNotConfiguredError, match="ELEVENLABS_API_KEY"):
            call()


def test_a_key_gives_the_real_client() -> None:
    assert isinstance(voice_from_settings(settings()), ElevenLabsVoice)


def test_settings_read_the_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("ELEVENLABS_API_KEY", TEST_KEY)
    monkeypatch.setenv("ELEVENLABS_TTS_MODEL", "eleven_v3")
    monkeypatch.setenv("ELEVENLABS_MAX_CHARS", "1234")
    config = ElevenLabsSettings()
    assert config.api_key.get_secret_value() == TEST_KEY
    assert (config.tts_model, config.max_chars) == ("eleven_v3", 1234)


def test_the_key_never_appears_in_a_repr() -> None:
    config = settings()
    assert TEST_KEY not in repr(config)
    assert TEST_KEY not in str(config.model_dump())


@pytest.mark.parametrize("field", ["max_chars", "tts_concurrency", "stt_concurrency", "max_attempts"])
def test_limits_must_be_positive(field: str) -> None:
    with pytest.raises(ValueError, match=field):
        ElevenLabsSettings.model_validate({"api_key": SecretStr(TEST_KEY), field: 0})


def test_the_http_client_has_base_url_key_header_and_timeouts() -> None:
    config = settings(connect_timeout_s=2.0, read_timeout_s=99.0)
    http = http_client_for(config, httpx.MockTransport(lambda _: httpx.Response(200)))
    assert str(http.base_url) == "https://api.elevenlabs.io"
    assert http.headers["xi-api-key"] == TEST_KEY
    assert (http.timeout.connect, http.timeout.read) == (2.0, 99.0)


@pytest.mark.parametrize("blank", ["", "   ", "\n"])
def test_a_blank_key_means_voice_is_off(monkeypatch: pytest.MonkeyPatch, blank: str) -> None:
    monkeypatch.setenv("ELEVENLABS_API_KEY", blank)
    assert isinstance(voice_from_settings(ElevenLabsSettings()), DisabledVoice)


def test_the_key_is_stripped_before_it_is_sent(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("ELEVENLABS_API_KEY", f"  {TEST_KEY}\n")
    assert ElevenLabsSettings().api_key.get_secret_value() == TEST_KEY


def test_the_key_never_appears_in_logs_or_errors(caplog: pytest.LogCaptureFixture) -> None:
    caplog.set_level(logging.DEBUG)
    r = rig(FakeElevenLabs().then(Reply(401, json=error_body("authentication_error", "invalid_api_key"))))
    with pytest.raises(VoiceAuthError) as raised:
        r.voice.synthesize("Hola", voice_id="v")
    assert TEST_KEY not in caplog.text
    assert TEST_KEY not in str(raised.value)
    assert TEST_KEY not in repr(raised.value.failure)


def test_concurrent_first_calls_share_one_client(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("ELEVENLABS_API_KEY", TEST_KEY)
    get_elevenlabs_settings.cache_clear()
    voice_module._voice.cache_clear()
    try:
        with ThreadPoolExecutor(max_workers=8) as pool:
            voices = list(pool.map(lambda _: get_voice(), range(8)))
        assert len({id(v) for v in voices}) == 1
    finally:
        voice_module._voice.cache_clear()
        get_elevenlabs_settings.cache_clear()


def test_concurrency_defaults_fit_the_free_plan() -> None:
    config = ElevenLabsSettings()
    assert (config.tts_concurrency, config.stt_concurrency) == (4, 8)
