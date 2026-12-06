"""The seia-fetcher image builds from the repo root, so `.dockerignore` must let
`packages/seia_fetch` into the context, and CI must build the image so a broken
`.dockerignore` fails in a PR (HIF-258)."""

from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def test_dockerignore_lets_seia_fetch_in() -> None:
    allowed = set((ROOT / ".dockerignore").read_text().split())
    assert "!packages/seia_fetch/**" in allowed


def test_dockerignore_still_excludes_secrets_and_junk() -> None:
    lines = (ROOT / ".dockerignore").read_text().splitlines()
    assert "**" in lines[: lines.index("!pyproject.toml")]
    for needed in ("**/.env", "**/.venv", "apps/platform/web/node_modules/"):
        assert needed in lines


def test_ci_builds_the_seia_fetcher_image() -> None:
    workflow = (ROOT / ".github/workflows/ci.yml").read_text()
    assert "seia-fetcher" in workflow
    assert "packages/seia_fetch/Dockerfile" in workflow
