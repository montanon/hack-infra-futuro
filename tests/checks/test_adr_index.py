from pathlib import Path

from scripts.checks import adr_index

GOOD = "# 0001. Use uv\n- Status: Accepted\n- Date: 2026-11-29\n\n## Context\n"
README = "# ADRs\n\n<!-- adr-index:start -->\n<!-- adr-index:end -->\n"


def _dir(tmp_path: Path, files: dict[str, str]) -> Path:
    for name, body in {"README.md": README, **files}.items():
        (tmp_path / name).write_text(body, encoding="utf-8")
    return tmp_path


def test_repo_adrs_are_valid_and_indexed() -> None:
    assert adr_index.main([]) == 0


def test_write_then_check(tmp_path: Path) -> None:
    d = _dir(tmp_path, {"0001-use-uv.md": GOOD})
    assert adr_index.main([], adr_dir=d) == 1  # index stale
    assert adr_index.main(["--write"], adr_dir=d) == 0
    assert "| [0001](0001-use-uv.md) | Use uv | Accepted |" in (d / "README.md").read_text()
    assert adr_index.main([], adr_dir=d) == 0


def test_bad_header_and_duplicates(tmp_path: Path) -> None:
    d = _dir(tmp_path, {"0001-a.md": GOOD, "0001-b.md": GOOD.replace("Use uv", "Other"), "0002-c.md": "# 0002. C\n"})
    _, errors = adr_index.collect(d)
    assert any("used twice" in e for e in errors)
    assert any("0002-c.md: line 2" in e for e in errors)


def test_superseded_target_must_exist(tmp_path: Path) -> None:
    d = _dir(tmp_path, {"0001-a.md": GOOD.replace("Accepted", "Superseded by 0009")})
    _, errors = adr_index.collect(d)
    assert errors == ["0001-a.md: superseded by 0009, which does not exist"]
