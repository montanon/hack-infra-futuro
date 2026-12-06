"""Tests for the PII scan of mined problem artifacts (HIF-129).

All fixture text is synthetic: the invented names below belong to nobody and exist only to
prove the detectors fire. No real PDF content, no real people's names.
"""

import json
from pathlib import Path

import pytest

from scripts.icsara_miner.pii_scan import (
    main,
    mask_name,
    redact_names,
    scan_artifact,
    scan_text,
)

HONORIFIC_TEXT = (
    "Se solicita al titular complementar la observación ingresada por don Fabricio Nombre "
    "Inventado en relación con la superficie útil construida."
)
ROLE_TEXT = (
    "Ante cualquier consulta comunicarse con Evaluadora Inventada Ficticia, quien indicó "
    "que el observante Ficticio Ejemplo Inventado pidió rectificar el acceso norte."
)
CLEAN_PROSE = (
    "Se solicita al titular rectificar lo indicado en el numeral de breve descripción del "
    "proyecto, donde especifica una superficie útil construida sin sentido."
)


def _kinds(text: str) -> list[str]:
    return [finding.kind for finding in scan_text(text)]


def test_honorific_followed_by_a_capitalized_name_is_a_finding() -> None:
    findings = scan_text(HONORIFIC_TEXT)
    honorifics = [f for f in findings if f.kind == "honorific"]
    assert len(honorifics) == 1
    assert honorifics[0].masked == mask_name("Fabricio Nombre Inventado")


def test_masked_output_never_carries_a_full_name_word() -> None:
    masked = mask_name("Fabricio Nombre Inventado")
    assert masked == "F*** N*** I***"
    for word in ("Fabricio", "Nombre", "Inventado"):
        assert word not in masked


def test_evaluator_and_observant_roles_are_findings() -> None:
    kinds = _kinds(ROLE_TEXT)
    assert kinds.count("role") == 2


def test_accented_names_after_dona_are_findings() -> None:
    findings = scan_text("la carta de doña María Inventada Ficticia se acompaña en copia")
    assert any(f.kind == "honorific" for f in findings)


def test_a_capitalized_sequence_outside_org_names_is_a_finding() -> None:
    text = "la SEREMI de Salud fue notificada; asistió Fabricio Nombre Inventado en representación"
    findings = scan_text(text)
    sequences = [f for f in findings if f.kind == "capitalized_sequence"]
    assert len(sequences) == 1
    assert sequences[0].masked == "F*** N*** I***"


def test_organisation_names_do_not_fire() -> None:
    text = (
        "la Dirección de Obras Hidrográficas y la Ilustre Municipalidad de Ejemplo emitieron "
        "pronunciamiento dentro del plazo"
    )
    assert scan_text(text) == []


def test_plain_lowercase_prose_is_clean() -> None:
    assert scan_text(CLEAN_PROSE) == []


def test_a_sequence_inside_an_honorific_match_is_not_double_counted() -> None:
    findings = scan_text(HONORIFIC_TEXT)
    assert [f.kind for f in findings].count("capitalized_sequence") == 0


def test_scan_artifact_maps_findings_to_problem_id_and_field() -> None:
    artifact = {
        "problems": [
            {"id": "R1-C1-001", "summary": HONORIFIC_TEXT, "agency": None},
            {"id": "R1-C1-002", "summary": CLEAN_PROSE, "agency": "SEREMI de Salud, don Fabricio Nombre Inventado"},
        ]
    }
    findings = scan_artifact(artifact)
    by_problem = {(f.problem_id, f.field) for f in findings}
    assert ("R1-C1-001", "summary") in by_problem
    assert ("R1-C1-002", "agency") in by_problem
    assert ("R1-C1-002", "summary") not in by_problem


def test_scan_artifact_on_clean_problems_finds_nothing() -> None:
    artifact = {
        "problems": [
            {"id": "R1-C1-001", "summary": CLEAN_PROSE, "agency": "SEREMI de Salud"},
        ]
    }
    assert scan_artifact(artifact) == []


def test_redact_names_replaces_the_name_and_rescans_clean() -> None:
    redacted = redact_names(HONORIFIC_TEXT)
    assert "Fabricio" not in redacted
    assert "[nombre]" in redacted
    assert scan_text(redacted) == []


def test_redact_names_covers_the_role_pattern() -> None:
    redacted = redact_names(ROLE_TEXT)
    assert "Inventada Ficticia" not in redacted
    assert "Ficticio Ejemplo Inventado" not in redacted
    assert scan_text(redacted) == []


def test_redact_names_leaves_clean_text_untouched() -> None:
    assert redact_names(CLEAN_PROSE) == CLEAN_PROSE


def test_cli_reports_masked_findings_and_exits_1(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    artifact = {"problems": [{"id": "R1-C1-001", "summary": HONORIFIC_TEXT, "agency": None}]}
    target = tmp_path / "9999999999.json"
    target.write_text(json.dumps(artifact), encoding="utf-8")
    assert main([str(target)]) == 1
    out = capsys.readouterr().out
    assert "9999999999" in out
    assert "F*** N*** I***" in out
    assert "Fabricio" not in out
    assert "Inventado" not in out


def test_cli_exits_0_on_a_clean_artifact(tmp_path: Path) -> None:
    artifact = {"problems": [{"id": "R1-C1-001", "summary": CLEAN_PROSE, "agency": None}]}
    target = tmp_path / "9999999999.json"
    target.write_text(json.dumps(artifact), encoding="utf-8")
    assert main([str(target)]) == 0
