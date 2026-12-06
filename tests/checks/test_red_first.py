"""The red-first check accepts a fix whose test fails on the old code and rejects one whose test passes."""

import os
import subprocess
from pathlib import Path

import pytest

from scripts.checks import red_first

ROOT = Path(__file__).resolve().parents[2]

BUGGY = "def add(a: int, b: int) -> int:\n    return a - b\n"
FIXED = "def add(a: int, b: int) -> int:\n    return a + b\n"
REPRODUCES = "from calc import add\n\n\ndef test_add() -> None:\n    assert add(2, 2) == 4\n"
TOO_WEAK = "from calc import add\n\n\ndef test_add() -> None:\n    assert add(2, 0) == 2\n"


def test_split_sorts_tests_from_code() -> None:
    s = red_first.split(
        [
            "apps/platform/api/platform_api/x.py",
            "tests/test_x.py",
            "tests/conftest.py",
            "apps/platform/web/src/a.test.tsx",
            "apps/platform/web/src/a.tsx",
            "README.md",
        ]
    )
    assert s.py_tests == ["tests/test_x.py"]
    assert s.web_tests == ["apps/platform/web/src/a.test.tsx"]
    assert s.code == ["apps/platform/api/platform_api/x.py", "apps/platform/web/src/a.tsx"]


def test_the_shared_web_package_counts_as_a_web_root() -> None:
    # packages/web is a workspace like the apps (ADR-0021): its tests run with vitest there.
    s = red_first.split(["packages/web/src/ui/ui.test.tsx", "packages/web/src/ui/Button.tsx"])
    assert s.web_tests == ["packages/web/src/ui/ui.test.tsx"]
    assert s.code == ["packages/web/src/ui/Button.tsx"]
    assert red_first.web_root("packages/web/src/ui/ui.test.tsx") == "packages/web"


@pytest.mark.parametrize(
    ("code", "verdict"),
    [
        (0, red_first.Verdict.GREEN),
        (1, red_first.Verdict.RED),
        (2, red_first.Verdict.WEAK_RED),
        (5, red_first.Verdict.EMPTY),
    ],
)
def test_pytest_exit_codes(code: int, verdict: red_first.Verdict) -> None:
    assert red_first.pytest_verdict(code) is verdict


def test_code_without_tests_fails() -> None:
    code, msgs = red_first.judge(red_first.split(["app/x.py"]), [])
    assert code == 1
    assert "adds or edits no test" in msgs[0]


def test_docs_only_passes() -> None:
    assert red_first.judge(red_first.split(["docs/adr/0002-x.md"]), [])[0] == 0


def _git(cwd: Path, *args: str) -> None:
    # Strip GIT_*: inside a git hook, GIT_DIR points at this repo and would hijack fixture repos.
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    subprocess.run(["git", *args], cwd=cwd, env=env, check=True, capture_output=True)


def test_temp_repo_init_ignores_leaked_git_dir(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Git exports GIT_DIR into hooks; `git init` for a temp repo must still create it."""
    gitdir = subprocess.run(
        ["git", "rev-parse", "--absolute-git-dir"], cwd=ROOT, check=True, capture_output=True, text=True
    ).stdout.strip()
    monkeypatch.setenv("GIT_DIR", gitdir)
    repo = tmp_path / "repo"
    repo.mkdir()
    _git(repo, "init", "-q", "-b", "main")
    assert (repo / ".git").is_dir()


def _repo(tmp_path: Path, test_body: str) -> Path:
    repo = tmp_path / "repo"
    (repo / "tests").mkdir(parents=True)
    _git(repo, "init", "-q", "-b", "main")
    _git(repo, "config", "user.email", "t@example.invalid")
    _git(repo, "config", "user.name", "t")
    (repo / "calc.py").write_text(BUGGY)
    (repo / "pyproject.toml").write_text('[tool.pytest.ini_options]\npythonpath = ["."]\n')
    _git(repo, "add", ".")
    _git(repo, "commit", "-qm", "base")
    _git(repo, "checkout", "-qb", "fix/add")
    (repo / "calc.py").write_text(FIXED)
    (repo / "tests" / "test_calc.py").write_text(test_body)
    _git(repo, "add", ".")
    _git(repo, "commit", "-qm", "fix")
    return repo


def _run(repo: Path, monkeypatch: pytest.MonkeyPatch) -> tuple[int, list[str]]:
    monkeypatch.setattr(red_first, "ROOT", repo)
    s = red_first.split(red_first.changed_files("main", "HEAD"))
    return red_first.judge(s, red_first.run_on_base("main", "HEAD", s))


def test_reproducing_test_is_red_on_base(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    code, msgs = _run(_repo(tmp_path, REPRODUCES), monkeypatch)
    assert code == 0, msgs
    assert "FAIL on the base" in msgs[0]


def test_test_that_passes_on_base_is_rejected(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    code, msgs = _run(_repo(tmp_path, TOO_WEAK), monkeypatch)
    assert code == 1
    assert "PASS on the base" in msgs[0]


def test_base_tree_loads_its_own_workspace_packages(tmp_path: Path) -> None:
    # The base run must load the OLD packages/web, not the branch's: third-party packages come from
    # the main checkout, workspace links point into the base tree (ADR-0021).
    repo, tree = tmp_path / "repo", tmp_path / "tree"
    (repo / "node_modules" / "react").mkdir(parents=True)
    (repo / "node_modules" / "@types" / "react").mkdir(parents=True)
    (repo / "node_modules" / "@hif").mkdir(parents=True)
    (repo / "packages" / "web").mkdir(parents=True)
    (repo / "node_modules" / "@hif" / "web").symlink_to(Path("../../packages/web"))
    (tree / "packages" / "web").mkdir(parents=True)

    red_first.link_node_modules(repo, tree)

    modules = tree / "node_modules"
    assert (modules / "@hif" / "web").resolve() == (tree / "packages" / "web").resolve()
    assert (modules / "react").resolve() == (repo / "node_modules" / "react").resolve()
    assert (modules / "@types" / "react").resolve() == (repo / "node_modules" / "@types" / "react").resolve()


def test_the_base_run_imports_the_base_trees_python_packages_not_the_editable_installs(tmp_path: Path) -> None:
    # HIF-168: the uv workspace installs each member editable from the main checkout, so without
    # this the "base" run imported the branch's fixed code and a real fix read as green.
    tree = tmp_path / "tree"
    tree.mkdir()
    (tree / "pyproject.toml").write_text('[tool.uv.workspace]\nmembers = ["packages/db", "apps/platform/api"]\n')

    env = red_first.base_python_env(tree, {"PYTHONPATH": "/elsewhere", "HOME": "/h"})

    assert env["PYTHONPATH"].split(os.pathsep) == [
        str(tree),
        str(tree / "packages" / "db"),
        str(tree / "apps" / "platform" / "api"),
        "/elsewhere",
    ]
    assert env["HOME"] == "/h"
