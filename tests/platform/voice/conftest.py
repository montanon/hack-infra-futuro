"""Isolate voice settings from the developer's environment and `.env`."""

import os
from pathlib import Path

import pytest


@pytest.fixture(autouse=True)
def _no_elevenlabs_env(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    for name in [k for k in os.environ if k.startswith("ELEVENLABS_")]:
        monkeypatch.delenv(name)
    monkeypatch.chdir(tmp_path)  # no `.env` here, so settings come only from the test
