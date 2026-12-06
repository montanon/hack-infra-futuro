"""Speech to text: the multipart request, the transcript we parse, and malformed answers."""

from collections.abc import Callable

import pytest

from platform_api.services.voice import (
    ElevenLabsVoice,
    TranscribeOptions,
    VoiceInputError,
    VoiceServerError,
)
from tests.platform.voice.fake import FakeElevenLabs, Reply, rig

TRANSCRIPT = {
    "language_code": "spa",
    "language_probability": 0.98,
    "text": "Buenas tardes.",
    "words": [
        {"text": "Buenas", "type": "word", "start": 0.1, "end": 0.5, "speaker_id": "speaker_0", "logprob": -0.1},
        {"text": " ", "type": "spacing", "start": 0.5, "end": 0.55, "speaker_id": "speaker_0", "logprob": 0.0},
        {"text": "tardes.", "type": "word", "start": 0.55, "end": 1.0, "speaker_id": "speaker_1", "logprob": -0.2},
    ],
    "transcription_id": "tr-1",
}


def _fields(content: bytes) -> str:
    return content.decode("utf-8", errors="replace")


def test_transcribe_sends_a_multipart_file_with_model_language_and_diarization() -> None:
    r = rig(FakeElevenLabs().then(Reply(json=TRANSCRIPT, headers={"request-id": "req-s"})))

    transcript = r.voice.transcribe(
        b"RIFFfakeaudio", filename="audiencia.wav", options=TranscribeOptions(diarize=True, num_speakers=2)
    )

    (request,) = r.fake.requests
    assert request.url.path == "/v1/speech-to-text"
    assert request.headers["content-type"].startswith("multipart/form-data")
    body = _fields(request.content)
    for name, value in [
        ("model_id", "scribe_v3"),
        ("language_code", "es"),
        ("diarize", "true"),
        ("num_speakers", "2"),
        ("timestamps_granularity", "word"),
    ]:
        assert f'name="{name}"\r\n\r\n{value}\r\n' in body
    assert 'name="file"; filename="audiencia.wav"' in body
    assert "RIFFfakeaudio" in body

    assert transcript.text == "Buenas tardes."
    assert (transcript.language_code, transcript.transcription_id) == ("spa", "tr-1")
    assert [w.speaker_id for w in transcript.words] == ["speaker_0", "speaker_0", "speaker_1"]
    assert transcript.words[2].kind == "word"
    assert transcript.words[2].end_s == 1.0
    assert transcript.receipt.request_id == "req-s"


def test_transcribe_url_sends_source_url_and_no_file() -> None:
    r = rig(FakeElevenLabs().then(Reply(json=TRANSCRIPT)))
    r.voice.transcribe_url("https://example.org/audiencia.mp3")
    body = _fields(r.fake.requests[0].content)
    assert 'name="source_url"\r\n\r\nhttps://example.org/audiencia.mp3\r\n' in body
    assert 'name="file"' not in body
    assert 'name="num_speakers"' not in body
    assert 'name="diarize"\r\n\r\nfalse\r\n' in body


def test_a_transcript_without_words_or_id_is_still_a_transcript() -> None:
    bare = {"language_code": "spa", "language_probability": 0.5, "text": ""}
    r = rig(FakeElevenLabs().then(Reply(json=bare)))
    transcript = r.voice.transcribe(b"a", filename="a.wav")
    assert (transcript.words, transcript.transcription_id) == ((), None)


@pytest.mark.parametrize(
    "call",
    [
        lambda v: v.transcribe(b"", filename="a.wav"),
        lambda v: v.transcribe_url("file:///etc/passwd"),
        lambda v: v.transcribe_url("ftp://example.org/a.mp3"),
        lambda v: v.transcribe(b"a", filename="a.wav", options=TranscribeOptions(num_speakers=0)),
        lambda v: v.transcribe(b"a", filename="a.wav", options=TranscribeOptions(num_speakers=33)),
    ],
)
def test_bad_input_is_refused_before_any_request(call: Callable[[ElevenLabsVoice], object]) -> None:
    r = rig(FakeElevenLabs())
    with pytest.raises(VoiceInputError):
        call(r.voice)
    assert r.fake.requests == []


@pytest.mark.parametrize(
    "reply",
    [
        Reply(content=b"<html>not json</html>"),
        Reply(json={"text": "missing the language"}),
        Reply(json={"language_code": "es", "language_probability": 1, "text": "x", "words": [{"text": "x"}]}),
    ],
)
def test_an_unreadable_transcript_is_a_server_error_that_may_have_been_billed(reply: Reply) -> None:
    r = rig(FakeElevenLabs().then(reply))
    with pytest.raises(VoiceServerError) as raised:
        r.voice.transcribe(b"a", filename="a.wav")
    assert raised.value.failure.code == "unexpected_response"
    assert raised.value.possible_charge is True
