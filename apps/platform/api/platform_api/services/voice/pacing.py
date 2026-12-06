"""Pacing: how long to wait before a retry, and how many calls may run at once."""

import random
import threading
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass

import httpx

from platform_api.services.voice.errors import VoiceBusyError


@dataclass(frozen=True)
class Backoff:
    """Full-jitter exponential backoff: a uniform wait in [0, min(cap, base * 2**(n-1))].

    ``retry-after-ms`` or ``retry-after`` (seconds), when present, sets a floor. Neither header is
    in ElevenLabs' docs (their SDK reads both), so they are best-effort; the cap still applies.
    """

    base_s: float
    cap_s: float
    rand: Callable[[], float] = random.random

    def asks_too_long(self, headers: httpx.Headers) -> bool:
        """The server asks for a longer wait than the cap: retrying sooner would only be refused."""
        return _retry_after_s(headers) > self.cap_s

    def delay(self, attempt: int, headers: httpx.Headers) -> float:
        ceiling = min(self.cap_s, self.base_s * 2.0 ** (attempt - 1))
        jittered = self.rand() * ceiling
        return min(self.cap_s, max(jittered, _retry_after_s(headers)))


def _retry_after_s(headers: httpx.Headers) -> float:
    for name, scale in (("retry-after-ms", 0.001), ("retry-after", 1.0)):
        try:
            return max(0.0, float(headers.get(name, "")) * scale)
        except ValueError:
            continue  # absent, or an HTTP date: ignore
    return 0.0


class Slots:
    """At most ``size`` calls in flight in this process. Waiting is bounded: past ``timeout_s``
    the caller gets ``VoiceBusyError`` instead of parking a server thread."""

    def __init__(self, name: str, size: int, timeout_s: float) -> None:
        self.name = name
        self.timeout_s = timeout_s
        self._semaphore = threading.BoundedSemaphore(size)

    @contextmanager
    def hold(self) -> Iterator[None]:
        if not self._semaphore.acquire(timeout=self.timeout_s):
            raise VoiceBusyError(f"no free {self.name} slot within {self.timeout_s:g} s")
        try:
            yield
        finally:
            self._semaphore.release()
