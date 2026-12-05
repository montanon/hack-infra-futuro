from datetime import date
from pathlib import Path

from scripts.checks import corpus_check

TODAY = date(2026, 12, 1)
FACT = "# Payku\n- Sources: https://docs.example.invalid\n- Last verified: 2026-11-29\n- Confidence: official\n\nBody\n"


def _corpus(tmp_path: Path, facts: dict[str, str], skill: str | None = None, readme: str | None = None) -> Path:
    """A corpus with one topic, 'sponsors', holding ``facts``."""
    corpus = tmp_path / "corpus"
    (corpus / "sponsors").mkdir(parents=True)
    (corpus / "SKILL.md").write_text(skill if skill is not None else "[Sponsors](sponsors/README.md)\n")
    links = "".join(f"[{name}]({name})\n" for name in facts)
    (corpus / "sponsors" / "README.md").write_text(readme if readme is not None else f"# Sponsors\n{links}")
    for name, body in facts.items():
        (corpus / "sponsors" / name).write_text(body)
    return corpus


def test_repo_corpus_is_valid() -> None:
    assert corpus_check.main([]) == 0


def test_valid_corpus_passes(tmp_path: Path) -> None:
    assert corpus_check.main([], corpus=_corpus(tmp_path, {"payku.md": FACT}), today=TODAY) == 0


def test_header_lines_are_required(tmp_path: Path) -> None:
    corpus = _corpus(tmp_path, {"bad.md": "# Bad\nsome text\n"})
    errors, _ = corpus_check.check_fact_file(corpus / "sponsors" / "bad.md", corpus, TODAY, 14)
    assert any("line 2" in e for e in errors)
    assert any("line 3" in e for e in errors)
    assert any("line 4" in e for e in errors)


def test_fact_not_linked_from_its_topic_index_fails(tmp_path: Path) -> None:
    corpus = _corpus(tmp_path, {"payku.md": FACT}, readme="# Sponsors\nnothing linked\n")
    assert corpus_check.check_indexes(corpus) == ["sponsors/payku.md is not linked from sponsors/README.md"]


def test_topic_index_not_linked_from_skill_fails(tmp_path: Path) -> None:
    corpus = _corpus(tmp_path, {"payku.md": FACT}, skill="no topics\n")
    assert corpus_check.check_indexes(corpus) == ["SKILL.md does not link sponsors/README.md"]


def test_folder_without_index_is_linked_from_skill(tmp_path: Path) -> None:
    corpus = _corpus(tmp_path, {"payku.md": FACT})
    (corpus / "shared").mkdir()
    (corpus / "shared" / "live-sources.md").write_text(FACT)
    assert corpus_check.check_indexes(corpus) == ["shared/live-sources.md is not linked from SKILL.md"]
    (corpus / "SKILL.md").write_text("[Sponsors](sponsors/README.md)\n[Live](shared/live-sources.md)\n")
    assert corpus_check.check_indexes(corpus) == []


def test_dead_link_fails(tmp_path: Path) -> None:
    corpus = _corpus(tmp_path, {"payku.md": FACT}, readme="# Sponsors\n[payku](payku.md)\n[gone](gone.md)\n")
    assert corpus_check.check_indexes(corpus) == ["sponsors/README.md: link to missing gone.md"]


def test_future_and_impossible_dates_fail(tmp_path: Path) -> None:
    corpus = _corpus(
        tmp_path, {"a.md": FACT.replace("2026-11-29", "2027-01-01"), "b.md": FACT.replace("2026-11-29", "2026-02-30")}
    )
    assert corpus_check.main([], corpus=corpus, today=TODAY) == 1
    errors_a, _ = corpus_check.check_fact_file(corpus / "sponsors" / "a.md", corpus, TODAY, 14)
    errors_b, _ = corpus_check.check_fact_file(corpus / "sponsors" / "b.md", corpus, TODAY, 14)
    assert any("in the future" in e for e in errors_a)
    assert any("not a real date" in e for e in errors_b)


def test_stale_file_warns_and_fails_only_when_strict(tmp_path: Path) -> None:
    corpus = _corpus(tmp_path, {"old.md": FACT.replace("2026-11-29", "2026-10-01")})
    assert corpus_check.main([], corpus=corpus, today=TODAY) == 0
    assert corpus_check.main(["--strict"], corpus=corpus, today=TODAY) == 1
