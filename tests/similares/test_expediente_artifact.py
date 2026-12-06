"""Acceptance tests for the committed expediente artifacts (HIF-37, task expediente-pack)."""

import json
from datetime import date
from pathlib import Path

import pytest

import hif_similares
from hif_similares.actors import ORG_TOKENS, EmisorKind
from hif_similares.expediente import (
    Hito,
    available_expedientes,
    dias_entre,
    hito_date,
    load_expediente,
)

DATA_DIR = Path(hif_similares.__file__).resolve().parent / "data"

BENCHMARK_EXPEDIENTES = ("2143763121", "2147933035", "2152236746", "2161802015")

ACTUACION_KEYS = {"row", "doc_type", "date", "folio", "numero_oficial", "emisor_kind", "agency", "hito"}


def test_an_artifact_is_committed_for_every_benchmark_expediente() -> None:
    assert available_expedientes() == BENCHMARK_EXPEDIENTES
    for expediente_id in BENCHMARK_EXPEDIENTES:
        assert (DATA_DIR / "expedientes" / f"{expediente_id}.json").is_file()
        assert (DATA_DIR / "problems" / f"{expediente_id}.json").is_file()


def test_actuaciones_are_ordered_and_keep_their_manifest_row() -> None:
    expediente = load_expediente("2161802015")
    rows = [a.row for a in expediente.actuaciones]
    assert len(rows) == 116
    assert rows[0] == 1
    assert rows == sorted(rows)
    assert len(set(rows)) == len(rows)
    dates = [a.date for a in expediente.actuaciones if a.date is not None]
    assert dates == sorted(dates)


def test_hitos_point_at_the_actuacion_that_created_them() -> None:
    expediente = load_expediente("2161802015")
    assert hito_date(expediente, Hito.PRESENTACION) == date(2024, 4, 11)
    assert hito_date(expediente, Hito.ADMISION) == date(2024, 4, 18)
    assert hito_date(expediente, Hito.ICSARA_1) == date(2024, 6, 3)
    assert hito_date(expediente, Hito.ICSARA_2) == date(2024, 12, 16)
    assert hito_date(expediente, Hito.RCA) == date(2025, 4, 30)
    icsara_row = expediente.hitos[Hito.ICSARA_1]
    actuacion = next(a for a in expediente.actuaciones if a.row == icsara_row)
    assert actuacion.doc_type.startswith("Informe consolidado de solicitud de aclaraciones")


def test_dias_entre_hitos_are_calendar_days() -> None:
    expediente = load_expediente("2161802015")
    assert dias_entre(expediente, Hito.PRESENTACION, Hito.RCA) == 384


def test_a_missing_hito_gives_none_not_zero() -> None:
    expediente = load_expediente("2152236746")
    assert hito_date(expediente, Hito.DESISTIMIENTO) is not None
    assert hito_date(expediente, Hito.RCA) is None
    assert dias_entre(expediente, Hito.PRESENTACION, Hito.RCA) is None


def test_no_actuacion_carries_a_person_name() -> None:
    kinds = {kind.value for kind in EmisorKind}
    for expediente_id in available_expedientes():
        raw = json.loads((DATA_DIR / "expedientes" / f"{expediente_id}.json").read_text(encoding="utf-8"))
        for actuacion in raw["actuaciones"]:
            assert set(actuacion) <= ACTUACION_KEYS
            assert actuacion["emisor_kind"] in kinds
            assert "destinatario" not in actuacion
            agency = actuacion["agency"]
            if agency is not None:
                assert any(token in agency for token in ORG_TOKENS)


def test_problems_cite_an_actuacion_of_their_own_expediente() -> None:
    expediente = load_expediente("2161802015")
    round_one = [p for p in expediente.problems if p.round == 1]
    assert len(round_one) == 125
    actuaciones = {a.row: a for a in expediente.actuaciones}
    for problem in expediente.problems:
        actuacion = actuaciones[problem.actuacion_row]
        assert "Informe consolidado" in actuacion.doc_type
    assert any(p.detectable for p in expediente.problems)


def test_coverage_names_the_rounds_that_were_not_mined() -> None:
    for expediente_id in ("2143763121", "2152236746", "2147933035"):
        expediente = load_expediente(expediente_id)
        assert expediente.problems == ()
        assert expediente.problems_coverage.level == "none"
        assert expediente.problems_coverage.not_mined_rows
        icsara_rows = {
            a.row for a in expediente.actuaciones if "ICSARA" in a.doc_type or "Informe consolidado" in a.doc_type
        }
        assert set(expediente.problems_coverage.not_mined_rows) <= icsara_rows
        assert "ADR-0014" in expediente.problems_coverage.note


def test_the_builder_writes_nothing_without_the_private_data(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("SEIA_DATA_DIR", str(tmp_path / "empty"))
    out_dir = tmp_path / "out"
    out_dir.mkdir()
    from scripts.expediente_pack import build

    assert build.build_all(out_dir) == 0
    assert list(out_dir.iterdir()) == []


def test_the_committed_artifacts_match_the_code_that_writes_them() -> None:
    from scripts.checks import expediente_data_check

    assert expediente_data_check.main() == 0
