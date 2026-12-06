"""Red-first check: the tests a fix adds must FAIL on the code before the fix.

A test written after the fix often passes for the wrong reason (it asserts what the code now
does, not what was broken). This check makes the order mechanical:

1. List the files the branch changed against its merge base with ``--base``.
2. Split them into test files and code files. A fix with code changes but no test changes fails.
3. Check out the merge base in a temporary worktree, copy ONLY the branch's test files into it,
   and run those tests there, on the old code.
4. Pass only if they fail there (red). CI then runs them on the branch, where they must pass (green).

Python tests run with this interpreter (``python -m pytest``); web tests run with vitest in their
workspace (``apps/<app>/web`` or ``packages/web``), using the main checkout's root
``node_modules`` (one npm workspace, ADR-0021).

Usage: ``python scripts/checks/red_first.py --base origin/<person>`` (``make red-first`` fills it in)
"""

from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
import tempfile
import tomllib
from collections.abc import Mapping
from dataclasses import dataclass
from enum import Enum
from pathlib import Path, PurePosixPath

ROOT = Path(__file__).resolve().parents[2]
PY_TEST = ("tests/",)
WEB_TEST_SUFFIXES = (".test.ts", ".test.tsx")
# Files that never count as "code" for this check.
NON_CODE = (".md", ".txt", ".png", ".svg", ".lock")
# pytest exit codes: 0 all passed, 1 some failed, 2 interrupted/collection error, 5 none collected.
PYTEST_FAILED, PYTEST_COLLECTION_ERROR, PYTEST_NO_TESTS = 1, 2, 5


class Verdict(Enum):
    RED = "red"  # the tests fail on the old code: the fix is proven
    WEAK_RED = "weak-red"  # they error at collection (e.g. importing a symbol that did not exist)
    GREEN = "green"  # they pass on the old code: they do not reproduce the bug
    EMPTY = "empty"  # nothing ran


@dataclass(frozen=True)
class Split:
    py_tests: list[str]
    web_tests: list[str]
    code: list[str]


def is_py_test(path: str) -> bool:
    p = PurePosixPath(path)
    return path.startswith(PY_TEST) and p.suffix == ".py" and p.name.startswith("test_")


def web_root(path: str) -> str | None:
    """The npm workspace a path belongs to (``apps/<app>/web`` or ``packages/web``), or None."""
    match PurePosixPath(path).parts:
        case ("apps", app, "web", _, *_):
            return f"apps/{app}/web"
        case ("packages", "web", _, *_):
            return "packages/web"
        case _:
            return None


def is_web_test(path: str) -> bool:
    return web_root(path) is not None and path.endswith(WEB_TEST_SUFFIXES)


def split(paths: list[str]) -> Split:
    py = [p for p in paths if is_py_test(p)]
    web = [p for p in paths if is_web_test(p)]
    tests = set(py) | set(web)
    code = [p for p in paths if p not in tests and not p.endswith(NON_CODE) and not p.startswith(("docs/", "tests/"))]
    return Split(py, web, code)


def pytest_verdict(code: int) -> Verdict:
    if code == 0:
        return Verdict.GREEN
    if code == PYTEST_FAILED:
        return Verdict.RED
    if code == PYTEST_COLLECTION_ERROR:
        return Verdict.WEAK_RED
    return Verdict.EMPTY  # 5 (no tests collected), 3/4 (internal/usage error)


def vitest_verdict(code: int) -> Verdict:
    return Verdict.GREEN if code == 0 else Verdict.RED


def _git(*args: str, cwd: Path | None = None) -> str:
    return subprocess.run(["git", *args], cwd=cwd or ROOT, check=True, capture_output=True, text=True).stdout


def changed_files(base: str, head: str) -> list[str]:
    out = _git("diff", "--name-only", "--diff-filter=AMR", f"{base}...{head}")
    return [line for line in out.splitlines() if line]


def link_node_modules(repo: Path, tree: Path) -> None:
    """Give ``tree`` the installed packages of ``repo`` without its workspace code.

    Third-party packages are linked from ``repo/node_modules``. A workspace package (an npm link
    pointing back into ``repo``, such as ``@hif/web``) is linked to the same path in ``tree``
    instead, so the base run tests the old ``packages/web``, not the branch's (ADR-0021).
    """
    repo, tree = repo.absolute(), tree.absolute()
    source, target = repo / "node_modules", tree / "node_modules"
    target.mkdir()
    root = repo.resolve()
    for entry in sorted(source.iterdir()):
        scoped = entry.name.startswith("@") and entry.is_dir() and not entry.is_symlink()
        for item in sorted(entry.iterdir()) if scoped else [entry]:
            link = target / item.relative_to(source)
            link.parent.mkdir(exist_ok=True)
            real = item.resolve()
            inside = item.is_symlink() and real.is_relative_to(root) and not real.is_relative_to(source.resolve())
            link.symlink_to(tree / real.relative_to(root) if inside else item)


def base_python_env(tree: Path, env: Mapping[str, str]) -> dict[str, str]:
    """``env`` with the base tree and its uv workspace members first on ``PYTHONPATH``.

    The workspace installs each member editable from the main checkout, so without this the base
    run would import the branch's fixed code and any real fix would read as green (HIF-168).
    """
    pyproject = tree / "pyproject.toml"
    config = tomllib.loads(pyproject.read_text()) if pyproject.exists() else {}
    members: list[str] = config.get("tool", {}).get("uv", {}).get("workspace", {}).get("members", [])
    paths = [str(tree), *(str(tree / member) for member in members)]
    if env.get("PYTHONPATH"):
        paths.append(env["PYTHONPATH"])
    return {**env, "PYTHONPATH": os.pathsep.join(paths)}


def run_on_base(base: str, head: str, s: Split) -> list[tuple[str, Verdict]]:
    merge_base = _git("merge-base", base, head).strip()
    # Resolve the head here: inside the worktree, `HEAD` names the merge base, not the branch.
    head = _git("rev-parse", "--verify", f"{head}^{{commit}}").strip()
    tmp = Path(tempfile.mkdtemp(prefix="red-first-"))
    tree = tmp / "tree"
    results: list[tuple[str, Verdict]] = []
    try:
        _git("worktree", "add", "--detach", str(tree), merge_base)
        # Only the tests move to the old code; everything else stays as it was before the fix.
        _git("checkout", head, "--", *s.py_tests, *s.web_tests, cwd=tree)
        if s.py_tests:
            proc = subprocess.run(
                [sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", *s.py_tests],
                cwd=tree,
                check=False,
                env=base_python_env(tree, os.environ),
            )
            results.append(("python", pytest_verdict(proc.returncode)))
        if s.web_tests and (ROOT / "node_modules").exists():
            link_node_modules(ROOT, tree)
        by_root: dict[str, list[str]] = {}
        for p in s.web_tests:
            by_root.setdefault(web_root(p) or "", []).append(p)
        for root, paths in by_root.items():
            rel = [str(PurePosixPath(p).relative_to(root)) for p in paths]
            proc = subprocess.run(["npx", "vitest", "run", *rel], cwd=tree / root, check=False)
            results.append(("web", vitest_verdict(proc.returncode)))
    finally:
        subprocess.run(["git", "worktree", "remove", "--force", str(tree)], cwd=ROOT, check=False, capture_output=True)
        shutil.rmtree(tmp, ignore_errors=True)
    return results


def judge(s: Split, results: list[tuple[str, Verdict]]) -> tuple[int, list[str]]:
    if not s.code:
        return 0, ["red-first: no code changed (tests or docs only); nothing to prove"]
    if not (s.py_tests or s.web_tests):
        return 1, [
            "red-first: this fix changes code but adds or edits no test.",
            "Write the test that reproduces the bug first, see it fail, then fix (skill: red-test-fix).",
        ]
    msgs, code = [], 0
    for suite, verdict in results:
        if verdict is Verdict.RED:
            msgs.append(f"red-first: {suite} tests FAIL on the base: the bug is reproduced. OK")
        elif verdict is Verdict.WEAK_RED:
            msgs.append(f"red-first: {suite} tests error at collection on the base (accepted, weak).")
            msgs.append("  Prefer a test that fails on an assertion, so it shows the bug, not a missing name.")
        elif verdict is Verdict.GREEN:
            code = 1
            msgs.append(f"red-first: {suite} tests PASS on the base, before the fix: they do not reproduce the bug.")
        else:
            code = 1
            msgs.append(f"red-first: {suite} tests did not run on the base.")
    return code, msgs


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Red-first check: a fix's tests must fail on the code before the fix.")
    parser.add_argument("--base", required=True, help="the PR's base, e.g. origin/seba (ADR-0013)")
    parser.add_argument("--head", default="HEAD")
    args = parser.parse_args(argv)
    try:
        s = split(changed_files(args.base, args.head))
    except subprocess.CalledProcessError as exc:
        print(f"red-first: cannot compare {args.head} with {args.base}: {exc.stderr.strip() or exc}")
        print("  Fetch the base first (git fetch origin) or pass --base <ref>.")
        return 2
    results = run_on_base(args.base, args.head, s) if s.code and (s.py_tests or s.web_tests) else []
    code, msgs = judge(s, results)
    print("\n".join(msgs))
    return code


if __name__ == "__main__":
    sys.exit(main())
