"""scripts/deploy.sh must push the image it just built (HIF-221)."""

import re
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


def test_docparse_is_built_from_its_own_directory_only_when_it_changed() -> None:
    """docparse's image is large and a roll restarts every parse in flight (HIF-244): deploy.sh tags it with the
    git tree hash of services/docparse and builds it, from that directory, only when ECR lacks that tag."""
    text = SCRIPT.read_text()
    tree = text.find("git rev-parse HEAD:services/docparse")
    check = text.find("describe-images")
    build = text.find('docker build --quiet -t "${PROJECT}-docparse:build" services/docparse')
    assert tree != -1, "deploy.sh must tag docparse with the tree hash of services/docparse"
    assert check != -1, "deploy.sh must check ECR for that tag before building"
    assert build != -1, "deploy.sh must build docparse from services/docparse"
    assert tree < check < build


def test_docparse_is_rolled_only_after_a_new_image() -> None:
    """The docparse service is rolled only when this deploy pushed a new image."""
    lines = [line for line in SCRIPT.read_text().splitlines() if "--service docparse" in line]
    assert lines, "deploy.sh must roll the docparse service"
    assert all("ROLL_DOCPARSE" in line for line in lines), "rolling docparse must be guarded by ROLL_DOCPARSE"


def _compose_built_services() -> set[str]:
    """Services in compose.yaml with a `build:` key (two-space service names, four-space keys)."""
    text = (SCRIPT.parents[1] / "compose.yaml").read_text()
    return set(re.findall(r"^  ([\w-]+):\n(?:    .*\n|\s*\n)*?    build:", text, re.MULTILINE))


def test_every_service_compose_builds_is_deployed() -> None:
    """A worker only in compose.yaml never ran in production and its queue stayed pending forever (HIF-252)."""
    text = SCRIPT.read_text()
    listed = set(" ".join(re.findall(r"^APP_SERVICES=\(([^)]*)\)", text, re.MULTILINE)).split())
    # db and docparse have their own build and roll step; seia-fetcher is never deployed by this script (HIF-275).
    missing = _compose_built_services() - listed - {"db", "docparse", "seia-fetcher"}
    assert not missing, f"deploy.sh builds and rolls no image for {sorted(missing)}"


def test_push_is_called_as_a_command() -> None:
    """`push"$x"` is one word, not a call to push: under `set -e` it aborts the deploy before any image is pushed."""
    assert not re.search(r"\bpush\"", SCRIPT.read_text()), 'call push with a space: push "<image>" "<repo>"'


def test_the_seia_fetcher_is_never_built_pushed_or_rolled() -> None:
    """Redeploying the seia-fetcher takes about an hour and restarts the queue: deploys leave it as it runs (HIF-275).
    Terraform still declares it (infra/seia_fetcher.tf), so no deploy deletes it."""
    code = [line for line in SCRIPT.read_text().splitlines() if not line.lstrip().startswith("#")]
    assert not [line for line in code if "seia-fetcher" in line or "WORKER_SERVICES" in line]
