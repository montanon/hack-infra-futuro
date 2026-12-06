import json
import os
import shutil
from pathlib import Path

import pytest

from scripts.map_dataset import build

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures"


def _make_data_dir(tmp_path: Path) -> Path:
    data_dir = tmp_path / "seia-data"
    (data_dir / build.GEOJSON_RELPATH).parent.mkdir(parents=True, exist_ok=True)
    (data_dir / build.KMZ_RELPATH).parent.mkdir(parents=True, exist_ok=True)
    (data_dir / build.SNIFA_RELPATH).parent.mkdir(parents=True, exist_ok=True)
    (data_dir / build.COMUNAS_RELPATH).parent.mkdir(parents=True, exist_ok=True)
    shutil.copy(FIXTURES / "sample_proyectos.geojson", data_dir / build.GEOJSON_RELPATH)
    shutil.copy(FIXTURES / "sample_proyectos.kmz", data_dir / build.KMZ_RELPATH)
    shutil.copy(FIXTURES / "sample_uf_instrumentos.csv", data_dir / build.SNIFA_RELPATH)
    shutil.copy(FIXTURES / "sample_comunas.geojson", data_dir / build.COMUNAS_RELPATH)
    return data_dir


def test_resolve_data_dir_defaults_to_data_seia(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("SEIA_DATA_DIR", raising=False)

    assert build.resolve_data_dir() == build.ROOT / "data" / "seia"


def test_resolve_data_dir_honours_the_environment_variable(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setenv("SEIA_DATA_DIR", str(tmp_path))

    assert build.resolve_data_dir() == tmp_path


def test_main_exits_zero_and_writes_nothing_when_the_data_dir_is_missing(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setenv("SEIA_DATA_DIR", str(tmp_path / "does-not-exist"))
    monkeypatch.setattr(build, "OUT_DIR", tmp_path / "out")

    exit_code = build.main()

    assert exit_code == 0
    assert not (tmp_path / "out").exists()
    assert "not available" in capsys.readouterr().out


def test_main_exits_zero_and_writes_nothing_when_the_data_dir_is_incomplete(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    data_dir = _make_data_dir(tmp_path)
    (data_dir / build.SNIFA_RELPATH).unlink()
    monkeypatch.setenv("SEIA_DATA_DIR", str(data_dir))
    monkeypatch.setattr(build, "OUT_DIR", tmp_path / "out")

    exit_code = build.main()

    assert exit_code == 0
    assert not (tmp_path / "out").exists()


def test_main_exits_zero_and_writes_nothing_without_the_comunas_layer(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """No comuna polygons, no validation: better no dataset than an unvalidated one (ADR-0014)."""
    data_dir = _make_data_dir(tmp_path)
    (data_dir / build.COMUNAS_RELPATH).unlink()
    monkeypatch.setenv("SEIA_DATA_DIR", str(data_dir))
    monkeypatch.setattr(build, "OUT_DIR", tmp_path / "out")

    exit_code = build.main()

    assert exit_code == 0
    assert not (tmp_path / "out").exists()


def test_main_writes_the_dataset_and_manifest_from_a_complete_data_dir(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    data_dir = _make_data_dir(tmp_path)
    out_dir = tmp_path / "out"
    monkeypatch.setenv("SEIA_DATA_DIR", str(data_dir))
    monkeypatch.setattr(build, "OUT_DIR", out_dir)
    monkeypatch.setattr(build, "KERNEL_CSV", FIXTURES / "sample_kernel_seia.csv")

    exit_code = build.main()

    assert exit_code == 0
    dataset = json.loads((out_dir / "projects.json").read_text(encoding="utf-8"))
    manifest = json.loads((out_dir / "manifest.json").read_text(encoding="utf-8"))

    # 7 export rows plus the kernel-only projects (105 is already in the export; 9004 has no
    # coordinates and never enters): 9001, 9002, 9003, 9005, 9006.
    assert len(dataset["rows"]) == 12
    assert manifest["counts"]["total"] == 12
    assert manifest["counts"]["unknown_status"] == 2
    assert manifest["counts"]["location_unvalidated"] == 5
    unvalidated_idx = dataset["columns"].index("location_unvalidated")
    row_by_id = {row[0]: row for row in dataset["rows"]}
    assert row_by_id[9001][unvalidated_idx] is True
    assert row_by_id[105][unvalidated_idx] is False
    assert 9004 not in row_by_id
    assert "validada" in manifest["scope"]
    assert manifest["kernel_snapshot_date"] == "2026-12-02"


def test_main_flags_the_planted_offshore_project_and_counts_it(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    """HIF-70: fixture 107 sits at the real Mirador Santa Sofía coordinates, in the open Pacific."""
    data_dir = _make_data_dir(tmp_path)
    out_dir = tmp_path / "out"
    monkeypatch.setenv("SEIA_DATA_DIR", str(data_dir))
    monkeypatch.setattr(build, "OUT_DIR", out_dir)
    monkeypatch.setattr(build, "KERNEL_CSV", FIXTURES / "sample_kernel_seia.csv")

    exit_code = build.main()

    assert exit_code == 0
    dataset = json.loads((out_dir / "projects.json").read_text(encoding="utf-8"))
    manifest = json.loads((out_dir / "manifest.json").read_text(encoding="utf-8"))

    suspect_idx = dataset["columns"].index("location_suspect")
    row_by_id = {row[0]: row for row in dataset["rows"]}
    assert row_by_id[107][suspect_idx] is True
    # The other rows sit inside the fixture's synthetic comuna polygon: not flagged.
    assert all(row[suspect_idx] is False for key, row in row_by_id.items() if key != 107)
    assert manifest["counts"]["location_suspect"] == 1


@pytest.mark.skipif(
    not os.environ.get("SEIA_DATA_DIR") or not Path(os.environ.get("SEIA_DATA_DIR", "")).is_dir(),
    reason="needs a local clone of the private montanon/seia-benchmark-data repo (ADR-0014)",
)
def test_main_matches_the_audited_counts_on_the_real_pipeline_data(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    out_dir = tmp_path / "out"
    monkeypatch.setattr(build, "OUT_DIR", out_dir)

    exit_code = build.main()

    assert exit_code == 0
    manifest = json.loads((out_dir / "manifest.json").read_text(encoding="utf-8"))
    counts = manifest["counts"]
    # HIF-167: the export's 29,368 plus the 657 kernel-only projects of the 2026-12-02 snapshot.
    assert counts["total"] == 30025
    assert counts["with_comuna"] == 18062
    assert counts["with_sector"] == 17646
    assert counts["with_year"] == 18587  # every kernel-only row carries a filing year
    assert counts["unknown_status"] == 25  # 23 export rows + 2 kernel rows outside the legend
    assert counts["location_unvalidated"] == 657

    # HIF-70: expediente 2149274883 (Mirador Santa Sofía) sits 500 km into the open Pacific.
    payload = json.loads((out_dir / "projects.json").read_text(encoding="utf-8"))
    suspect_idx = payload["columns"].index("location_suspect")
    row_by_id = {row[0]: row for row in payload["rows"]}
    assert row_by_id[2149274883][suspect_idx] is True
    assert row_by_id[2152000654][suspect_idx] is True  # División Andina
    assert row_by_id[2141535007][suspect_idx] is True  # Edificio Estacionamientos Plaza Gabriela
    # Exactly the corrupted-digit continental class (17), one row with projected metre
    # coordinates, and one far-offshore Magallanes well: no aquaculture false positives.
    assert counts["location_suspect"] == 19
