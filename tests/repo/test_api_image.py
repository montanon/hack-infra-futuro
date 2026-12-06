"""The platform API image holds every workspace package the API imports (J-01).

The image is built from the repo root, filtered by `.dockerignore`, and installs with
`uv sync --package platform-api`. A workspace package the API imports must be let into the build
context, copied by the Dockerfile and declared by platform-api; miss one and the container dies on
import (hif_similares was missing, so `make up` and the deploy failed).
"""

import re
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
API = ROOT / "apps/platform/api"
IMPORT = re.compile(r"^\s*(?:from|import)\s+([a-z_][a-z0-9_]*)", re.MULTILINE)


def _members() -> dict[str, str]:
    """Import name -> member dir, for each workspace package except the API."""
    root = tomllib.loads((ROOT / "pyproject.toml").read_text())
    found: dict[str, str] = {}
    for member in root["tool"]["uv"]["workspace"]["members"]:
        if member == "apps/platform/api":
            continue
        for init in (ROOT / member).glob("*/__init__.py"):
            found[init.parent.name] = member
    return found


def _api_imports() -> set[str]:
    return {m for py in (API / "platform_api").rglob("*.py") for m in IMPORT.findall(py.read_text(encoding="utf-8"))}


def _imported_members() -> dict[str, str]:
    imported = {name: member for name, member in _members().items() if name in _api_imports()}
    assert "hif_similares" in imported  # the scan itself works
    return imported


def test_the_dockerfile_copies_every_imported_package() -> None:
    copies = set(re.findall(r"^COPY\s+(\S+)\s", (API / "Dockerfile").read_text(), re.MULTILINE))
    missing = {name: member for name, member in _imported_members().items() if member not in copies}
    assert missing == {}


def test_the_build_context_lets_every_imported_package_in() -> None:
    allowed = set((ROOT / ".dockerignore").read_text().split())
    missing = {name: member for name, member in _imported_members().items() if f"!{member}/**" not in allowed}
    assert missing == {}


def test_platform_api_declares_every_imported_package() -> None:
    declared = set(tomllib.loads((API / "pyproject.toml").read_text())["project"]["dependencies"])
    missing = []
    for name, member in _imported_members().items():
        dist = tomllib.loads((ROOT / member / "pyproject.toml").read_text())["project"]["name"]
        if dist not in declared:
            missing.append(f"{name} ({dist})")
    assert missing == []
