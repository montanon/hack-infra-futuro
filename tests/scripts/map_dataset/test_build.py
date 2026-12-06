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
    shutil.copy(FIXTURES / "sample_proyectos.geojson", data_dir / build.GEOJSON_RELPATH)
    shutil.copy(FIXTURES / "sample_proyectos.kmz", data_dir / build.KMZ_RELPATH)
    shutil.copy(FIXTURES / "sample_uf_instrumentos.csv", data_dir / build.SNIFA_RELPATH)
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


def test_main_writes_the_dataset_and_manifest_from_a_complete_data_dir(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    data_dir = _make_data_dir(tmp_path)
    out_dir = tmp_path / "out"
    monkeypatch.setenv("SEIA_DATA_DIR", str(data_dir))
    monkeypatch.setattr(build, "OUT_DIR", out_dir)

    exit_code = build.main()

    assert exit_code == 0
    dataset = json.loads((out_dir / "projects.json").read_text(encoding="utf-8"))
    manifest = json.loads((out_dir / "manifest.json").read_text(encoding="utf-8"))

    assert len(dataset["rows"]) == 6
    assert manifest["counts"]["total"] == 6
    assert manifest["counts"]["unknown_status"] == 1
    assert "validada" in manifest["scope"]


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
    assert counts["total"] == 29368
    assert counts["with_comuna"] == 18062
    assert counts["with_sector"] == 17646
    assert counts["with_year"] == 17930
    assert counts["unknown_status"] == 23
