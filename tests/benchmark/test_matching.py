"""Matching rules that keep the benchmark score honest on the real gold locators (HIF-25 review)."""

import json
from pathlib import Path

import pytest

from scripts.benchmark.findings import MAX_REFS, Finding, FindingsFormatError, load_findings
from scripts.benchmark.gold import GOLD_ST5_ICSARA1, GoldFormatError, GoldObservation, load_gold
from scripts.benchmark.score import refs_match, score


def finding_file(tmp_path: Path, *refs_per_finding: list[str]) -> Path:
    path = tmp_path / "findings.json"
    items = [{"id": f"f{i + 1}", "refs": refs, "summary": "s"} for i, refs in enumerate(refs_per_finding)]
    path.write_text(json.dumps({"findings": items}), encoding="utf-8")
    return path


def gold(*rows: tuple[str, tuple[str, ...]]) -> list[GoldObservation]:
    return [GoldObservation(obs_id, "", refs) for obs_id, refs in rows]


@pytest.mark.parametrize(
    ("finding", "gold_ref"),
    [
        ("dia-cap1#1.5.1.", "dia-cap1#1.5.1"),
        ("dia-cap1#1.8.6.6)", "dia-cap1#1.8.6.6"),
        ("dia-form#Vida Util", "dia-form#Vida Útil"),
        ("dia-form#Vida Útil", "dia-form#Vida Útil"),
        ("DIA-CAP1#tabla  1-4", "dia-cap1#Tabla 1-4"),
        ("dia-cap3#Art. 6 RSEIA letra d)", "dia-cap3#Art. 6 RSEIA letra d)"),
        ("dia-cap6#Tabla 6-1/DS 54/1994", "dia-cap6#Tabla 6-1/DS 54/1994"),
        ("dia-anexo-3.3", "dia-anexo-3.3"),
        ("dia-anexo-1.7#3.7.2", "dia-anexo-1.7#3.7.2"),
        ("dia-cap1#1.5", "dia-cap1#1.5.1"),
        ("dia-cap1#1.5.1.2", "dia-cap1#1.5.1"),
    ],
)
def test_real_locator_shapes_match(finding: str, gold_ref: str) -> None:
    assert refs_match(finding, gold_ref)


@pytest.mark.parametrize(
    ("finding", "gold_ref"),
    [
        ("dia-cap1#1", "dia-cap1#1.5.1"),
        ("dia-cap1", "dia-cap1#1.5.1"),
        ("dia-cap1", "dia-cap1"),
        ("dia-form", "dia-form"),
        ("dia-cap1#1.6.30", "dia-cap1#1.6.3"),
        ("dia-anexo-3.3", "dia-anexo-3.7"),
        ("dia-cap2#1.5.1", "dia-cap1#1.5.1"),
    ],
)
def test_broad_or_different_locators_do_not_match(finding: str, gold_ref: str) -> None:
    assert not refs_match(finding, gold_ref)


def test_one_finding_is_credited_to_one_observation_however_many_refs_it_cites() -> None:
    g = gold(("A", ("dia-cap1#1.5.1",)), ("B", ("dia-cap1#1.5.1",)), ("C", ("dia-cap1#1.6.3",)))
    findings = load_findings_from(["dia-cap1#1.5.1", "dia-cap1#1.6.3"])
    result = score(g, findings)
    assert len(result.caught) == 1


def test_two_findings_on_a_shared_locator_catch_two_observations() -> None:
    g = gold(("A", ("dia-cap1#1.5.1",)), ("B", ("dia-cap1#1.5.1",)))
    result = score(g, load_findings_from(["dia-cap1#1.5.1"], ["dia-cap1#1.5.1"]))
    assert result.caught == {"A": ["f1"], "B": ["f2"]}


def test_a_repeat_finding_earns_no_extra_credit_and_is_not_noise() -> None:
    g = gold(("A", ("dia-cap1#1.5.1",)))
    result = score(g, load_findings_from(["dia-cap1#1.5.1"], ["dia-cap1#1.5.1"]))
    assert result.caught == {"A": ["f1", "f2"]}
    assert result.noise == []


def test_the_exact_locator_wins_over_a_parent_section() -> None:
    g = gold(("A", ("dia-cap1#1.5.1",)), ("B", ("dia-cap1#1.5",)))
    assert score(g, load_findings_from(["dia-cap1#1.5"])).caught == {"B": ["f1"]}


def test_every_real_gold_observation_is_reachable_by_citing_its_own_refs() -> None:
    real = load_gold(GOLD_ST5_ICSARA1)
    findings = load_findings_from(*[list(g.refs[:MAX_REFS]) for g in real])
    assert len(score(real, findings).caught) == len(real) == 26


def test_a_finding_with_too_many_refs_is_rejected(tmp_path: Path) -> None:
    refs = [f"dia-cap1#1.{i}" for i in range(MAX_REFS + 1)]
    with pytest.raises(FindingsFormatError, match=f"at most {MAX_REFS}"):
        load_findings(finding_file(tmp_path, refs))


def test_a_findings_file_that_is_not_utf8_is_rejected(tmp_path: Path) -> None:
    path = tmp_path / "findings.json"
    path.write_bytes(b'{"findings": ["\xff"]}')
    with pytest.raises(FindingsFormatError, match="UTF-8"):
        load_findings(path)


def test_a_gold_file_without_the_needed_columns_is_rejected(tmp_path: Path) -> None:
    path = tmp_path / "gold.csv"
    path.write_text("id,label\nx,pre_filing_detectable\n", encoding="utf-8")
    with pytest.raises(GoldFormatError, match="evidence_ref, obs_id"):
        load_gold(path)


def test_cli_reports_a_missing_gold_file_and_exits_nonzero(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    from scripts.benchmark.__main__ import main

    assert main([str(finding_file(tmp_path, ["dia-cap1#1.5"])), "--gold", str(tmp_path / "none.csv")]) == 2
    assert "none.csv" in capsys.readouterr().err


def load_findings_from(*refs_per_finding: list[str]) -> list[Finding]:
    return [Finding(f"f{i + 1}", tuple(refs), "s", "") for i, refs in enumerate(refs_per_finding)]
