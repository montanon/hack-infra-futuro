"""link_agents makes .claude/{skills,rules} point into .agents/ whatever git checked out."""

import os
from pathlib import Path

import pytest

from scripts import link_agents


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    for name in link_agents.LINKS:
        (tmp_path / ".agents" / name).mkdir(parents=True)
        (tmp_path / ".agents" / name / "marker.md").write_text(name)
    (tmp_path / ".claude").mkdir()
    return tmp_path


def _resolves(repo: Path, name: str) -> bool:
    return (repo / ".claude" / name / "marker.md").read_text() == name


def test_creates_links_and_is_idempotent(repo: Path) -> None:
    assert link_agents.main(repo) == 0
    assert all(_resolves(repo, n) for n in link_agents.LINKS)
    assert (repo / ".claude" / "skills").readlink() == Path("../.agents/skills")
    assert link_agents.ensure_link(repo, "skills") == ".claude/skills: ok"
    assert (repo / ".kiro" / "skills" / "marker.md").read_text() == "skills"
    assert link_agents.ensure_link(repo, "skills", tool=".kiro") == ".kiro/skills: ok"


def test_replaces_a_symlink_checked_out_as_a_text_file(repo: Path) -> None:
    (repo / ".claude" / "skills").write_text("../.agents/skills")
    assert link_agents.ensure_link(repo, "skills") == ".claude/skills: symlink created"
    assert _resolves(repo, "skills")


def test_refuses_to_replace_real_content(repo: Path) -> None:
    (repo / ".claude" / "rules").mkdir()
    (repo / ".claude" / "rules" / "mine.md").write_text("keep me")
    with pytest.raises(link_agents.LinkError, match="real directory with content"):
        link_agents.ensure_link(repo, "rules")
    (repo / ".claude" / "skills").write_text("something else")
    with pytest.raises(link_agents.LinkError, match="not a checked-out link"):
        link_agents.ensure_link(repo, "skills")


def test_falls_back_to_a_junction_on_windows(repo: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    def no_symlinks(*_args: object, **_kwargs: object) -> None:
        raise OSError("symlinks not permitted")

    made: list[tuple[Path, Path]] = []
    real_symlink = os.symlink  # the patch below replaces os.symlink itself

    def fake_junction(link: Path, target: Path) -> None:
        made.append((link, target))
        real_symlink(target, link, target_is_directory=True)  # stand-in for mklink /J

    monkeypatch.setattr(os, "symlink", no_symlinks)
    monkeypatch.setattr(link_agents, "_junction", fake_junction)
    assert (
        link_agents.ensure_link(repo, "skills", windows=True)
        == ".claude/skills: junction created (symlinks unavailable)"
    )
    assert made == [(repo / ".claude" / "skills", repo / ".agents" / "skills")]


def test_without_symlinks_off_windows_it_says_why(repo: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    def no_symlinks(*_args: object, **_kwargs: object) -> None:
        raise OSError("read-only file system")

    monkeypatch.setattr(os, "symlink", no_symlinks)
    with pytest.raises(link_agents.LinkError, match="cannot create the symlink"):
        link_agents.ensure_link(repo, "skills", windows=False)
