"""A fake ElevenLabs: an httpx MockTransport that answers from a script, in order, and records
every request it sees, so the voice tests run with no network and no key."""

from collections.abc import Callable
from dataclasses import dataclass, field

import httpx
from pydantic import SecretStr

from platform_api.services.voice import ElevenLabsVoice, http_client_for
from platform_api.settings import ElevenLabsSettings

TEST_KEY = "test-key-not-real"


@dataclass
class Reply:
    status: int = 200
    content: bytes = b""
    json: object = None
    headers: dict[str, str] = field(default_factory=dict)


Step = Reply | type[httpx.TransportError] | Callable[[httpx.Request], httpx.Response]


class FakeElevenLabs:
    def __init__(self) -> None:
        self.script: list[Step] = []
        self.requests: list[httpx.Request] = []

    def then(self, step: Step) -> "FakeElevenLabs":
        self.script.append(step)
        return self

    def handle(self, request: httpx.Request) -> httpx.Response:
        request.read()
        self.requests.append(request)
        if not self.script:
            raise AssertionError(f"unexpected request {request.method} {request.url}")
        step = self.script.pop(0)
        if isinstance(step, Reply):
            if step.json is not None:
                return httpx.Response(step.status, json=step.json, headers=step.headers)
            return httpx.Response(step.status, content=step.content, headers=step.headers)
        if isinstance(step, type):
            raise step("scripted transport failure", request=request)
        return step(request)


def error_body(type_: str, code: str, *, request_id: str = "req-err", param: str | None = None) -> object:
    return {
        "detail": {"type": type_, "code": code, "message": f"{code} happened", "request_id": request_id, "param": param}
    }


def settings(**overrides: object) -> ElevenLabsSettings:
    values: dict[str, object] = {"api_key": SecretStr(TEST_KEY), **overrides}
    return ElevenLabsSettings.model_validate(values)


@dataclass
class Rig:
    fake: FakeElevenLabs
    voice: ElevenLabsVoice
    sleeps: list[float]


def rig(fake: FakeElevenLabs, *, rand: Callable[[], float] = lambda: 1.0, **overrides: object) -> Rig:
    """A real ElevenLabsVoice over the fake; sleeps are recorded, not slept."""
    config = settings(**overrides)
    sleeps: list[float] = []
    http = http_client_for(config, httpx.MockTransport(fake.handle))
    return Rig(fake, ElevenLabsVoice(http, config, sleep=sleeps.append, rand=rand), sleeps)
