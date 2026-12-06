"""Artifact-assembly and gold-comparison tests for the offline ICSARA miner (HIF-85).

The miner never runs at runtime; these tests exercise the artifact assembly with an
injected text extractor, never a real PDF.
"""

import json
from pathlib import Path

from scripts.icsara_miner.mine import (
    build_problems_artifact,
    compare_with_gold,
    find_actuacion_docs,
    mine_expediente,
)
from tests.scripts.icsara_fixtures import fake_extractor, write_data_dir


def test_find_actuacion_docs_matches_row_prefix(tmp_path: Path) -> None:
    data_dir = write_data_dir(tmp_path)
    pdfs = find_actuacion_docs(data_dir, "9999999999", 37)
    assert len(pdfs) == 1
    assert pdfs[0].name == "fake.pdf"
    assert find_actuacion_docs(data_dir, "9999999999", 40) == []


def test_mine_expediente_builds_the_hif37_artifact(tmp_path: Path) -> None:
    data_dir = write_data_dir(tmp_path)
    artifact = mine_expediente(data_dir, "9999999999", extract_text=fake_extractor)
    problems = artifact["problems"]
    first = problems[0]
    assert first["id"] == "R1-C1-001"
    assert first["round"] == 1
    assert first["actuacion_row"] == 37
    assert first["theme"] == "descripcion_proyecto"
    assert first["outcome"] == "complement"  # cited by round-2 obs 1.1
    assert first["agency"] is None
    assert first["evidence_refs"]
    assert first["summary"]
    r2 = [p for p in problems if p["round"] == 2]
    assert r2[0]["actuacion_row"] == 89
    # A round-2 item's outcome is its own stance toward the round-1 answer it cites.
    assert r2[0]["outcome"] == "complement"  # obs 1.1 cites respuesta 1 with "complementar"
    by_id_r2 = {p["id"]: p for p in r2}
    assert by_id_r2["R2-C2-2.1"]["outcome"] is None  # cites nothing


def test_outcome_reiterated_beats_complement(tmp_path: Path) -> None:
    data_dir = write_data_dir(tmp_path)
    artifact = mine_expediente(data_dir, "9999999999", extract_text=fake_extractor)
    by_id = {p["id"]: p for p in artifact["problems"]}
    # Round-2 obs 1.2 cites "respuesta 4 de la Adenda" with "se reitera": strongest verb wins.
    assert by_id["R1-C3-004"]["outcome"] == "reiterated"
    assert by_id["R1-C1-001"]["outcome"] == "complement"
    assert by_id["R1-C1-002"]["outcome"] is None  # never cited in round 2


def test_coverage_declares_not_mined_rows_and_unattributed(tmp_path: Path) -> None:
    data_dir = write_data_dir(tmp_path)
    artifact = mine_expediente(data_dir, "9999999999", extract_text=fake_extractor)
    coverage = artifact["problems_coverage"]
    assert coverage["mined_rows"] == [37, 89]
    assert coverage["not_mined_rows"] == []
    assert coverage["unattributed"] == len(artifact["problems"])
    assert coverage["level"] == "full"


def test_unmined_icsara_row_is_declared_never_invented(tmp_path: Path) -> None:
    data_dir = write_data_dir(tmp_path)
    artifact = mine_expediente(data_dir, "9999999999", extract_text=lambda _d, _r: None)
    assert artifact["problems"] == []
    coverage = artifact["problems_coverage"]
    assert coverage["mined_rows"] == []
    assert coverage["not_mined_rows"] == [37, 89]
    assert coverage["level"] == "none"


def test_artifact_never_contains_person_names(tmp_path: Path) -> None:
    data_dir = write_data_dir(tmp_path)
    artifact = mine_expediente(data_dir, "9999999999", extract_text=fake_extractor)
    blob = json.dumps(artifact, ensure_ascii=False)
    for forbidden in ("Fabricio Nombre Inventado", "Evaluadora Inventada", "Firmante Inventado", "Directora Inventada"):
        assert forbidden not in blob


def test_artifact_matches_the_expediente_reader_contract(tmp_path: Path) -> None:
    from hif_similares.expediente import _problem_from_json

    data_dir = write_data_dir(tmp_path)
    artifact = mine_expediente(data_dir, "9999999999", extract_text=fake_extractor)
    for raw in artifact["problems"]:
        problem = _problem_from_json(raw)  # raises on contract violation
        assert problem.round in (1, 2)


# ── Gold comparison ────────────────────────────────────────────────────────────

GOLD_ROWS = [
    {"obs_id": "R1-C1-001", "dia_chapter": "Descripción de proyecto", "round2_outcome": "complement"},
    {"obs_id": "R1-C1-002", "dia_chapter": "Descripción de proyecto", "round2_outcome": ""},
    {"obs_id": "R1-C2-003", "dia_chapter": "Normativa ambiental aplicable", "round2_outcome": "reiterated"},
]


def test_compare_with_gold_reports_matched_missing_extra(tmp_path: Path) -> None:
    data_dir = write_data_dir(tmp_path)
    artifact = mine_expediente(data_dir, "9999999999", extract_text=fake_extractor)
    round1 = [p for p in artifact["problems"] if p["round"] == 1]
    report = compare_with_gold(round1, GOLD_ROWS)
    assert report["gold_total"] == 3
    assert report["reproduced"] == 3
    assert report["missing"] == []
    assert report["extra"] == ["R1-C3-004", "R1-C3-005", "R1-C3-006"]
    assert report["outcome_agreement"]["R1-C1-001"] is True
    assert report["outcome_agreement"]["R1-C2-003"] is False


def test_build_problems_artifact_is_json_serialisable() -> None:
    artifact = build_problems_artifact(
        problems=[],
        mined_rows=[37],
        not_mined_rows=[89],
        unattributed=0,
        notes={89: "no PDF downloaded"},
    )
    blob = json.dumps(artifact, ensure_ascii=False)
    assert '"not_mined_rows": [89]' in blob


def test_the_coverage_note_declares_the_mid_sentence_names_limitation() -> None:
    artifact = build_problems_artifact(
        problems=[],
        mined_rows=[37],
        not_mined_rows=[],
        unattributed=0,
        notes={},
    )
    note = artifact["problems_coverage"]["note"]
    assert "do not redact person names" in note
