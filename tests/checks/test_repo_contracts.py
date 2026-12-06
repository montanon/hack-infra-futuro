"""Repository-wide contracts that are cheap enough to run on every test run."""

from pathlib import Path

from scripts.checks import alembic_single_head, map_data_check, skills_check


def test_alembic_has_one_head() -> None:
    assert len(alembic_single_head.heads()) == 1


def test_the_committed_map_dataset_matches_the_code() -> None:
    assert map_data_check.main() == 0


def test_every_skill_is_loadable() -> None:
    assert skills_check.main() == 0


def test_skill_name_must_match_folder(tmp_path: Path) -> None:
    skill = tmp_path / "good-name" / "SKILL.md"
    skill.parent.mkdir()
    skill.write_text("---\nname: other\ndescription: x\n---\n[gone](missing.md)\n")
    errors = skills_check.check_skill(skill)
    assert any("must equal the folder name" in e for e in errors)
    assert any("missing file" in e for e in errors)
