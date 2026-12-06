"""The one-shot CLI, on the scripted engine."""

import json
from pathlib import Path

import pytest

from hif_docparse.__main__ import main
from tests.conftest import SCRIPTED, scripted


@pytest.fixture(autouse=True)
def scripted_engine(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DOCPARSE_ENGINE", SCRIPTED)


def test_prints_a_parse_result(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    file = tmp_path / "Nombre de una persona.pdf"
    file.write_bytes(scripted("ok:3"))
    assert main(["parse", str(file), "--max-pages", "2"]) == 0
    result = json.loads(capsys.readouterr().out)
    assert (result["page_count"], result["truncated"], len(result["pages"])) == (3, True, 2)
    assert "Nombre" not in json.dumps(result)  # the file name never reaches the output


def test_unsupported_and_unparseable_exit_non_zero(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    text = tmp_path / "a.txt"
    text.write_bytes(b"plain")
    assert main(["parse", str(text)]) == 2
    bad = tmp_path / "b.pdf"
    bad.write_bytes(scripted("unparseable"))
    assert main(["parse", str(bad)]) == 1
    assert "unparseable" in capsys.readouterr().err
