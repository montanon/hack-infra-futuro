"""The API's Docker image holds every workspace package the API imports (HIF-187).

`make up` and the production deploy (`scripts/deploy.sh`) build `apps/platform/api/Dockerfile`.
A workspace package the API imports but the image leaves out breaks the build (the package is
outside the `.dockerignore` allowlist) or the start (`uv sync --package platform-api` does not
install a package the API does not declare). Neither shows up in the Python tests, which run on
the full workspace.
"""

import re
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
API = ROOT / "apps" / "platform" / "api"
IMPORT = re.compile(r"^\s*(?:from|import) (hif_[a-z_]+)", re.MULTILINE)


def _members() -> dict[str, tuple[str, Path]]:
    """Import name -> (distribution name, member directory) for every workspace package."""
    workspace = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    members: dict[str, tuple[str, Path]] = {}
    for member in workspace["tool"]["uv"]["workspace"]["members"]:
        project = tomllib.loads((ROOT / member / "pyproject.toml").read_text(encoding="utf-8"))
        for package in project["tool"]["hatch"]["build"]["targets"]["wheel"]["packages"]:
            members[package] = (project["project"]["name"], Path(member))
    return members


def _imports(directory: Path) -> set[str]:
    return {m for path in directory.rglob("*.py") for m in IMPORT.findall(path.read_text(encoding="utf-8"))}


def _needed() -> tuple[set[str], set[Path]]:
    """The packages the API imports directly, and every member directory the image needs."""
    members = _members()
    direct = {members[m][0] for m in _imports(API / "platform_api") if m in members}
    dirs = {Path("apps/platform/api")}
    todo = [m for m in _imports(API / "platform_api") if m in members]
    while todo:
        _, directory = members[todo.pop()]
        if directory in dirs:
            continue
        dirs.add(directory)
        todo += [m for m in _imports(ROOT / directory) if m in members]
    return direct, dirs


def test_the_api_declares_every_workspace_package_it_imports() -> None:
    project = tomllib.loads((API / "pyproject.toml").read_text(encoding="utf-8"))
    declared = {re.split(r"[<>=\[ ;]", d, maxsplit=1)[0] for d in project["project"]["dependencies"]}
    direct, _ = _needed()
    assert direct - {"platform-api"} <= declared, f"missing from {API / 'pyproject.toml'}: {direct - declared}"


def test_the_api_image_copies_every_workspace_package_it_needs() -> None:
    dockerfile = (API / "Dockerfile").read_text(encoding="utf-8")
    copied = {Path(src) for src, dst in re.findall(r"^COPY (\S+) (\S+)$", dockerfile, re.MULTILINE) if src == dst}
    _, needed = _needed()
    assert needed <= copied, f"not copied into the image: {sorted(map(str, needed - copied))}"


def test_the_build_context_allows_every_package_the_image_copies() -> None:
    allowed = {
        Path(line[1:].removesuffix("/**"))
        for line in (ROOT / ".dockerignore").read_text(encoding="utf-8").splitlines()
        if line.startswith("!") and line.endswith("/**")
    }
    _, needed = _needed()
    assert needed <= allowed, f"outside the .dockerignore allowlist: {sorted(map(str, needed - allowed))}"
