import time
from collections.abc import Callable, Iterator
from pathlib import Path

import pytest

from hif_docparse.leg import Leg, LegState
from hif_docparse.samples import text_pdf
from hif_docparse.settings import Settings

SCRIPTED = "tests.scripted_engine:build"


def settings(**overrides: object) -> Settings:
    base: dict[str, object] = {"engine": SCRIPTED, "timeout_s": 5.0, "ready_timeout_s": 30.0, "max_restarts": 2}
    return Settings.model_validate(base | overrides)


def scripted(action: str) -> bytes:
    """A real PDF that tells the scripted engine what to do."""
    return text_pdf([["documento"]]) + f"%SCRIPT:{action}\n".encode()


def wait_until(predicate: Callable[[], bool], seconds: float = 30.0) -> None:
    deadline = time.monotonic() + seconds
    while not predicate():
        if time.monotonic() > deadline:
            raise AssertionError("timed out waiting")
        time.sleep(0.05)


@pytest.fixture
def make_leg() -> Iterator[Callable[..., Leg]]:
    legs: list[Leg] = []

    def make(**overrides: object) -> Leg:
        leg = Leg(settings(**overrides))
        legs.append(leg)
        leg.start()
        return leg

    yield make
    for leg in legs:
        leg.close()


@pytest.fixture
def ready_leg(make_leg: Callable[..., Leg]) -> Leg:
    leg = make_leg()
    wait_until(lambda: leg.state is LegState.READY)
    return leg


@pytest.fixture
def doc(tmp_path: Path) -> Callable[[str], Path]:
    def write(action: str) -> Path:
        path = tmp_path / f"{action}.pdf"
        path.write_bytes(scripted(action))
        return path

    return write
