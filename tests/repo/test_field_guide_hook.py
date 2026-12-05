"""The SessionStart hook hands the field guide to every new session, and never blocks one."""

import importlib.util
import json
import subprocess
import sys
from pathlib import Path
from types import ModuleType

import pytest

ROOT = Path(__file__).resolve().parents[2]
HOOK = ROOT / ".agents" / "hooks" / "field_guide.py"


def _load() -> ModuleType:
    spec = importlib.util.spec_from_file_location("field_guide_hook", HOOK)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


hook = _load()


def test_the_hook_process_prints_the_guide_as_session_context() -> None:
    env = {"CLAUDE_PROJECT_DIR": str(ROOT), "PATH": "/usr/bin:/bin"}
    result = subprocess.run(
        [sys.executable, str(HOOK)], capture_output=True, text=True, check=False, timeout=30, env=env
    )
    assert result.returncode == 0, result.stderr
    out = json.loads(result.stdout)["hookSpecificOutput"]
    assert out["hookEventName"] == "SessionStart"
    assert out["additionalContext"].startswith("# Field guide")


def test_a_missing_guide_prints_nothing_and_does_not_block(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert hook.main(tmp_path) == 0
    assert capsys.readouterr().out == ""
