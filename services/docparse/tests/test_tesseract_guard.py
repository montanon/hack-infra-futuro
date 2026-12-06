"""The OSD guard: a low-confidence orientation reads as upright; everything else passes through untouched."""

import os
import subprocess
from pathlib import Path

import pytest

GUARD = Path(__file__).resolve().parents[1] / "hif_docparse" / "tesseract-osd-guard"

OSD = """Page number: 0
Orientation in degrees: 180
Rotate: 180
Orientation confidence: {confidence}
Script: Latin
Script confidence: 0.50
"""


def run_guard(tmp_path: Path, args: list[str], confidence: str = "0.36", exit_code: int = 0) -> tuple[int, str]:
    fake = tmp_path / "tesseract"
    reply = OSD.format(confidence=confidence)
    fake.write_text(f"#!/bin/sh\necho \"args:$*\" >&2\ncat <<'X'\n{reply}X\nexit {exit_code}\n")
    fake.chmod(0o755)
    env = os.environ | {"DOCPARSE_TESSERACT": str(fake), "DOCPARSE_OSD_MIN_CONFIDENCE": "2.0"}
    done = subprocess.run([str(GUARD), *args], capture_output=True, text=True, env=env, check=False)
    return done.returncode, done.stdout


OSD_ARGS = ["--psm", "0", "-l", "osd", "page.png", "stdout"]


def test_low_confidence_reads_as_upright(tmp_path: Path) -> None:
    code, out = run_guard(tmp_path, OSD_ARGS, confidence="0.36")
    assert code == 0
    assert "Orientation in degrees: 0" in out
    assert "Rotate: 0" in out
    assert "Script: Latin" in out


def test_a_confident_rotation_stands(tmp_path: Path) -> None:
    _, out = run_guard(tmp_path, OSD_ARGS, confidence="8.67")
    assert "Orientation in degrees: 180" in out
    assert "Rotate: 180" in out


@pytest.mark.parametrize("args", [["--version"], ["-l", "spa+eng", "page.png", "stdout", "tsv"]])
def test_other_calls_pass_through(tmp_path: Path, args: list[str]) -> None:
    _, out = run_guard(tmp_path, args, confidence="0.1")
    assert "Orientation in degrees: 180" in out  # untouched: only --psm 0 is filtered


def test_a_tesseract_failure_propagates(tmp_path: Path) -> None:
    code, _ = run_guard(tmp_path, OSD_ARGS, exit_code=1)
    assert code != 0  # docling then logs the OSD failure and OCRs the region unrotated
