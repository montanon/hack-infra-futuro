from pathlib import Path

import pytest

from scripts import corpus_tool
from scripts.checks import corpus_check

SKILL = """---
name: corpus
---
| Topic | Covers | Start at |
|---|---|---|
| Sponsors | APIs | [sponsors/README.md](sponsors/README.md) |
| Live sources | URLs | [shared/live-sources.md](shared/live-sources.md) |
"""
SPONSORS = "# Sponsors\n\n| Sponsor | What | Confidence | Read |\n|---|---|---|---|\n"
LIVE = "# Live\n- Sources: https://example.invalid\n- Last verified: 2026-11-29\n- Confidence: official\n"


@pytest.fixture
def corpus(tmp_path: Path) -> Path:
    root = tmp_path / "corpus"
    (root / "sponsors").mkdir(parents=True)
    (root / "shared").mkdir()
    (root / "SKILL.md").write_text(SKILL)
    (root / "sponsors" / "README.md").write_text(SPONSORS)
    (root / "shared" / "live-sources.md").write_text(LIVE)
    return root


def test_new_topic_is_linked_above_live_sources(corpus: Path) -> None:
    corpus_tool.new_topic(corpus, "judging", "Judging", "Criteria and weights")
    rows = [ln for ln in (corpus / "SKILL.md").read_text().splitlines() if ln.startswith("| ")]
    assert rows[-2] == "| Judging | Criteria and weights | [judging/README.md](judging/README.md) |"
    assert rows[-1].startswith("| Live sources")
    assert corpus_check.check_indexes(corpus) == []


def test_new_file_fills_columns_by_header_and_passes_the_check(corpus: Path) -> None:
    corpus_tool.new_file(
        corpus,
        "sponsors",
        "buk",
        title="Buk",
        answers="HR platform",
        sources=["https://example.invalid"],
        confidence="official",
    )
    assert "| Buk | HR platform | official | [buk.md](buk.md) |" in (corpus / "sponsors" / "README.md").read_text()
    assert corpus_check.main([], corpus=corpus) == 0


def test_question_tables_get_the_question_in_the_first_column(corpus: Path) -> None:
    (corpus / "sponsors" / "README.md").write_text("# S\n\n| Question | Read |\n|---|---|\n")
    corpus_tool.new_file(
        corpus,
        "sponsors",
        "prizes",
        title="Prizes",
        answers="How is the prize split?",
        sources=["src"],
        confidence="second-hand",
    )
    assert "| How is the prize split? | [prizes.md](prizes.md) |" in (corpus / "sponsors" / "README.md").read_text()


def test_refuses_to_overwrite_and_validates_input(corpus: Path) -> None:
    corpus_tool.new_file(corpus, "sponsors", "buk", title="Buk", answers="HR", sources=["src"], confidence="official")
    with pytest.raises(corpus_tool.CorpusToolError, match="already exists"):
        corpus_tool.new_file(
            corpus, "sponsors", "buk", title="Buk", answers="HR", sources=["src"], confidence="official"
        )
    with pytest.raises(corpus_tool.CorpusToolError, match="does not exist"):
        corpus_tool.new_file(corpus, "nope", "x", title="X", answers="x", sources=["src"], confidence="official")
    with pytest.raises(corpus_tool.CorpusToolError, match="kebab-case"):
        corpus_tool.new_file(
            corpus, "sponsors", "Bad Slug", title="X", answers="x", sources=["src"], confidence="official"
        )
    with pytest.raises(corpus_tool.CorpusToolError, match="source"):
        corpus_tool.new_file(corpus, "sponsors", "y", title="Y", answers="y", sources=[], confidence="official")
    with pytest.raises(corpus_tool.CorpusToolError, match="already exists"):
        corpus_tool.new_topic(corpus, "sponsors", "Sponsors", "x")


def test_touch_updates_date_and_adds_a_new_source_once(corpus: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(corpus_tool, "_today", lambda: "2026-12-05")
    corpus_tool.touch(corpus, "shared/live-sources.md", "kickoff")
    corpus_tool.touch(corpus, "shared/live-sources.md", "kickoff")
    lines = (corpus / "shared" / "live-sources.md").read_text().splitlines()
    assert lines[1] == "- Sources: https://example.invalid, kickoff"
    assert lines[2] == "- Last verified: 2026-12-05"


def test_cli_reports_errors_without_a_traceback(corpus: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert corpus_tool.main(["touch", "missing.md"], corpus=corpus) == 1
    assert "does not exist" in capsys.readouterr().out
