"""scripts/deploy.sh must push the image it just built (HIF-221)."""

from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[2] / "scripts" / "deploy.sh"


def test_compose_project_name_is_pinned_before_the_build() -> None:
    """Compose names images <project>-<service>. With COMPOSE_PROJECT_NAME set in the caller's shell the build
    produced another name and the script pushed the previous deploy's `hif-<service>:latest` as if it were new."""
    text = SCRIPT.read_text()
    pin = text.find('export COMPOSE_PROJECT_NAME="$PROJECT"')
    build = text.find("docker compose build")
    assert pin != -1, "deploy.sh must pin COMPOSE_PROJECT_NAME to $PROJECT"
    assert build != -1
    assert pin < build, "COMPOSE_PROJECT_NAME must be pinned before `docker compose build`"
