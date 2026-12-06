"""The benchmark scorer: gold observations against a checker's findings (HIF-25)."""

import json
from pathlib import Path

import pytest

from scripts.benchmark.findings import FindingsFormatError, load_findings
from scripts.benchmark.gold import GOLD_ST5_ICSARA1, load_gold
from scripts.benchmark.score import format_report, score

GOLD_HEADER = (
    "obs_id,dia_chapter,label,detect_kind,evidence_ref,round2_outcome,parent_obs_id,"
    "agency_attributed,annotator,confidence,notes\n"
)


def write_gold(tmp_path: Path) -> Path:
    path = tmp_path / "gold.csv"
    path.write_text(
        GOLD_HEADER
        + "R1-C1-001,Cap 1,pre_filing_detectable,other,dia-cap1#1.5.1;dia-cap1#Tabla 1-4,,,,a,high,n\n"
        + "R1-C1-002,Cap 1,pre_filing_detectable,internal_contradiction,dia-cap1#1.6.3,,,,a,high,n\n"
        + "R1-C2-003,Cap 2,expert_judgement,,dia-cap2#2.1,,,,a,high,n\n",
        encoding="utf-8",
    )
    return path


def write_findings(tmp_path: Path, findings: object) -> Path:
    path = tmp_path / "findings.json"
    path.write_text(json.dumps(findings), encoding="utf-8")
    return path


def test_only_pre_filing_detectable_observations_are_gold(tmp_path: Path) -> None:
    gold = load_gold(write_gold(tmp_path))
    assert [g.obs_id for g in gold] == ["R1-C1-001", "R1-C1-002"]


def test_the_real_st5_gold_set_has_26_detectable_observations() -> None:
    gold = load_gold(GOLD_ST5_ICSARA1)
    assert len(gold) == 26
    assert all(g.refs for g in gold)


def test_a_finding_at_a_parent_section_catches_the_observation(tmp_path: Path) -> None:
    gold = load_gold(write_gold(tmp_path))
    findings = load_findings(
        write_findings(tmp_path, {"findings": [{"id": "f1", "refs": ["dia-cap1#1.5"], "summary": "s"}]})
    )
    result = score(gold, findings)
    assert result.caught == {"R1-C1-001": ["f1"]}
    assert result.noise == []


def test_a_bare_chapter_ref_catches_nothing(tmp_path: Path) -> None:
    gold = load_gold(write_gold(tmp_path))
    findings = load_findings(
        write_findings(tmp_path, {"findings": [{"id": "f1", "refs": ["dia-cap1"], "summary": "s"}]})
    )
    result = score(gold, findings)
    assert result.caught == {}
    assert result.noise == ["f1"]


def test_section_prefix_matching_respects_dot_boundaries(tmp_path: Path) -> None:
    gold = load_gold(write_gold(tmp_path))
    findings = load_findings(
        write_findings(tmp_path, {"findings": [{"id": "f1", "refs": ["dia-cap1#1.6.30"], "summary": "s"}]})
    )
    assert score(gold, findings).caught == {}


def test_tables_and_case_are_matched_exactly_ignoring_case(tmp_path: Path) -> None:
    gold = load_gold(write_gold(tmp_path))
    findings = load_findings(
        write_findings(tmp_path, {"findings": [{"id": "f1", "refs": ["DIA-CAP1#tabla 1-4"], "summary": "s"}]})
    )
    assert score(gold, findings).caught == {"R1-C1-001": ["f1"]}


def test_report_lists_score_each_observation_and_noise(tmp_path: Path) -> None:
    gold = load_gold(write_gold(tmp_path))
    findings = load_findings(
        write_findings(
            tmp_path,
            {
                "findings": [
                    {"id": "f1", "refs": ["dia-cap1#1.5.1"], "summary": "s"},
                    {"id": "f2", "refs": ["dia-cap9#9.1"], "summary": "s"},
                ]
            },
        )
    )
    assert format_report(score(gold, findings)) == (
        "caught 1 of 2 pre-filing detectable observations (50%)\n"
        "noise: 1 of 2 findings matched no detectable observation\n"
        "\n"
        "R1-C1-001  caught  f1\n"
        "R1-C1-002  missed\n"
        "\n"
        "unmatched findings: f2\n"
    )


@pytest.mark.parametrize(
    ("payload", "message"),
    [
        ([], "top level must be an object"),
        ({}, "'findings' must be a list"),
        ({"findings": [{"refs": ["dia-cap1#1"], "summary": "s"}]}, "finding 0: 'id' must be a non-empty string"),
        ({"findings": [{"id": "f1", "refs": [], "summary": "s"}]}, "finding f1: 'refs' must be a non-empty list"),
        ({"findings": [{"id": "f1", "refs": ["dia-cap1#1"]}]}, "finding f1: 'summary' must be a non-empty string"),
        (
            {"findings": [{"id": "f1", "refs": ["x"], "summary": "s"}, {"id": "f1", "refs": ["x"], "summary": "s"}]},
            "duplicate finding id f1",
        ),
    ],
)
def test_invalid_findings_files_are_rejected(tmp_path: Path, payload: object, message: str) -> None:
    with pytest.raises(FindingsFormatError, match=message):
        load_findings(write_findings(tmp_path, payload))


def test_cli_prints_the_report(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    from scripts.benchmark.__main__ import main

    findings = write_findings(tmp_path, {"findings": [{"id": "f1", "refs": ["dia-cap1#1.6.3"], "summary": "s"}]})
    assert main([str(findings), "--gold", str(write_gold(tmp_path))]) == 0
    assert capsys.readouterr().out.startswith("caught 1 of 2 pre-filing detectable observations (50%)\n")


def test_cli_reports_an_invalid_file_and_exits_nonzero(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    from scripts.benchmark.__main__ import main

    assert main([str(write_findings(tmp_path, []))]) == 2
    assert "top level must be an object" in capsys.readouterr().err
