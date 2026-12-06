"""The deployed database is seeded from the api image with the public demo only (HIF-235).

`scripts/seed_public.sh` runs `make demo-up-public`'s steps inside the platform-api image, where there is no make
and no uv; `scripts/deploy.sh --seed` runs it as a one-off task. Its steps must not drift from the Makefile's, every
file it reads must be in the image, and the private `data/seia` submodule must never enter the build context.
"""

import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SEED = ROOT / "scripts" / "seed_public.sh"
DATA_ARG = re.compile(r"\b(data/seed/\S+)")


def _make_recipe(target: str) -> str:
    text = (ROOT / "Makefile").read_text()
    match = re.search(rf"^{re.escape(target)}:.*\n((?:\t.*\n)+)", text, re.MULTILINE)
    assert match, f"no {target} target in the Makefile"
    return match.group(1)


def _steps(text: str) -> list[str]:
    """The python module each line runs, with its arguments, ignoring how it is launched (uv run, step, make)."""
    found = re.findall(r"python -m (\S+(?: [^\s$#]+)*)", text)
    return [line.strip() for line in found]


def test_the_seed_runs_every_import_of_the_public_demo() -> None:
    expected = _steps(_make_recipe("import-seed-public")) + _steps(_make_recipe("import-cases"))
    assert expected, "the Makefile recipes were not read"
    assert [s for s in _steps(SEED.read_text()) if s in expected] == expected


def test_the_seed_ends_with_the_public_demos_and_their_check() -> None:
    steps = _steps(SEED.read_text())
    assert steps[-2:] == ["scripts.seia_replay.demos --public", "scripts.demo_check --public"]


def test_every_seed_file_is_in_the_image() -> None:
    copies = set(re.findall(r"^COPY\s+(\S+)\s", (ROOT / "apps/platform/api/Dockerfile").read_text(), re.MULTILINE))
    allowed = set((ROOT / ".dockerignore").read_text().split())
    for path in DATA_ARG.findall(SEED.read_text()):
        assert (ROOT / path).is_file(), path
    for needed in ("scripts", "data/seed", ".agents/skills/corpus/seia/gold"):
        assert needed in copies, f"the Dockerfile does not copy {needed}"
        assert f"!{needed}/**" in allowed, f".dockerignore does not let {needed} in"


def test_the_private_submodule_never_enters_the_image() -> None:
    lines = (ROOT / ".dockerignore").read_text().split()
    assert not [line for line in lines if line.startswith("!") and ("data/seia" in line or line in ("!data/**", "!**"))]
    copies = re.findall(r"^COPY\s+(\S+)\s", (ROOT / "apps/platform/api/Dockerfile").read_text(), re.MULTILINE)
    assert not [c for c in copies if c in ("data", "data/", ".", "./") or c.startswith("data/seia")]


def test_deploy_runs_the_seed_only_when_asked() -> None:
    text = (ROOT / "scripts" / "deploy.sh").read_text()
    assert "--seed) RUN_SEED=1" in text
    assert 'if [[ "$RUN_SEED" == 1 ]]' in text
    override = re.search(r'containerOverrides.*?"name\\?":\\?"(\w+)\\?".*?"command\\?":\[(.*?)\]', text)
    assert override, "deploy.sh must override the task's command"
    assert override.group(1) == "migrate", "the override must name the migrate task's container"
    assert "scripts/seed_public.sh" in override.group(2)
    assert '[[ "$task" == arn:* ]]' in text, "a task run-task could not place must fail the deploy"
    assert '[[ "$code" == 0 ]]' in text, "a failed seed must fail the deploy"
    workflow = (ROOT / ".github/workflows/deploy.yml").read_text()
    assert "inputs.seed && '--seed'" in workflow


def test_the_private_export_is_git_ignored_and_only_its_readme_is_tracked() -> None:
    ignored = subprocess.run(
        ["git", "check-ignore", "-q", "data/private/icsara_text.json"], cwd=ROOT, check=False
    ).returncode
    assert ignored == 0, "data/private/icsara_text.json must be git-ignored"
    readme = subprocess.run(["git", "check-ignore", "-q", "data/private/README.md"], cwd=ROOT, check=False).returncode
    assert readme == 1, "data/private/README.md must not be ignored"
    tracked = subprocess.run(
        ["git", "ls-files", "data/private"], cwd=ROOT, check=True, capture_output=True, text=True
    ).stdout.split()
    assert tracked == ["data/private/README.md"]


def test_the_image_admits_the_observation_text_export_and_nothing_else_private() -> None:
    lines = (ROOT / ".dockerignore").read_text().split()
    private = [line for line in lines if line.startswith("!data/") and not line.startswith("!data/seed/")]
    # The README keeps the directory in the context, so the COPY works when the export is absent (CI, a clone).
    assert private == ["!data/private/README.md", "!data/private/icsara_text.json"]
    copies = re.findall(r"^COPY\s+(\S+)\s+(\S+)", (ROOT / "apps/platform/api/Dockerfile").read_text(), re.MULTILINE)
    assert ("data/private", "data/private") in copies
    assert (ROOT / "data/private/README.md").is_file()


def test_deploy_exports_the_observation_text_before_it_builds() -> None:
    text = (ROOT / "scripts" / "deploy.sh").read_text()
    export = text.index("python -m scripts.seia_replay.observation_text export")
    assert export < text.index("docker compose build")
    assert "the image goes without the ICSARA observation text" in text
