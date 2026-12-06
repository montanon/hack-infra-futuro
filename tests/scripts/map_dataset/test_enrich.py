import json
from pathlib import Path
from typing import cast

import pytest

from scripts.map_dataset import enrich
from scripts.map_dataset.build import KERNEL_CSV
from scripts.map_dataset.kernel import KernelProject, load_kernel_inventory
from scripts.map_dataset.pack import COLUMNS, Row

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures"

BASE_COLUMNS = COLUMNS[:-1]

# The four similares of the owner's e2e verification (HIF-167): pinned so the regenerated
# dataset can never again leave a similares marker without a base-map counterpart.
PINNED_IDS = {2129514339, 2129514388, 2131454383, 2131714234}


def _base_payload() -> dict[str, object]:
    return {
        "columns": BASE_COLUMNS,
        "comunas": ["Santiago"],
        "sectors": ["Energía"],
        "rows": [
            [105, "Proyecto Cinco", -70.5, -33.5, "DIA", "aprobado", 0, 0, 2010, False],
            [107, "Mirador Santa Sofía", -76.547776, -33.361024, "DIA", "aprobado", 0, 0, 2021, True],
        ],
    }


def _kernel() -> list[KernelProject]:
    return load_kernel_inventory(FIXTURES / "sample_kernel_seia.csv")


def _rows(payload: dict[str, object]) -> list[Row]:
    return cast("list[Row]", payload["rows"])


def test_merge_kernel_appends_kernel_only_rows_flagged_unvalidated() -> None:
    merged = enrich.merge_kernel(_base_payload(), _kernel())

    assert merged["columns"] == COLUMNS
    idx = {name: i for i, name in enumerate(COLUMNS)}
    row_by_id = {row[idx["id"]]: row for row in _rows(merged)}
    # 105 is already in the base: never duplicated, never re-flagged.
    assert len(row_by_id) == 2 + 5
    assert row_by_id[105][idx["location_unvalidated"]] is False
    assert row_by_id[105][idx["location_suspect"]] is False
    # The suspect flag of the base is untouched.
    assert row_by_id[107][idx["location_suspect"]] is True
    added = row_by_id[9001]
    assert added[idx["location_unvalidated"]] is True
    assert added[idx["location_suspect"]] is False
    assert added[idx["comuna"]] is None
    assert added[idx["sector"]] is None
    assert added[idx["year"]] == 2014
    assert added[idx["status"]] == "aprobado"
    # 9004 has no coordinates: it never enters.
    assert 9004 not in row_by_id


def test_merge_kernel_is_idempotent() -> None:
    once = enrich.merge_kernel(_base_payload(), _kernel())
    twice = enrich.merge_kernel(once, _kernel())

    assert twice["rows"] == once["rows"]


def test_merge_kernel_fails_loudly_on_a_shape_it_cannot_explain() -> None:
    broken = {**_base_payload(), "columns": ["id", "name"]}
    with pytest.raises(ValueError, match="unexpected columns"):
        enrich.merge_kernel(broken, _kernel())


def test_count_rows_recomputes_every_count_from_the_rows() -> None:
    merged = enrich.merge_kernel(_base_payload(), _kernel())

    counts = enrich.count_rows(merged)

    assert counts["total"] == 7
    assert counts["with_comuna"] == 2
    assert counts["with_year"] == 2 + 4  # kernel rows: 9005 has no filing date
    assert counts["unknown_status"] == 1  # 9003 (Caducado) is outside the legend's buckets
    assert counts["location_suspect"] == 1
    assert counts["location_unvalidated"] == 5


def test_enrich_manifest_states_the_mixed_provenance() -> None:
    merged = enrich.merge_kernel(_base_payload(), _kernel())
    counts = enrich.count_rows(merged)
    old_manifest: dict[str, object] = {
        "capture_date": "2026-12-05",
        "scope": "Projects with a validated location only.",
        "sources": [{"file": "geodata/layers/sea/seia_proyectos.geojson", "publisher": "SEA", "attribution": "a"}],
        "counts": {},
    }

    manifest = enrich.enrich_manifest(old_manifest, counts)

    assert manifest["kernel_snapshot_date"] == "2026-12-02"
    assert "no validada por el SEA" in cast("str", manifest["scope"])
    files = [s["file"] for s in cast("list[dict[str, str]]", manifest["sources"])]
    assert "geodata/layers/sea/seia_proyectos.geojson" in files
    assert "data/seed/seia/proyectos_seia.csv" in files
    assert manifest["counts"] == counts


def test_main_rewrites_both_files_in_place(tmp_path: Path) -> None:
    data_dir = tmp_path / "map-data"
    data_dir.mkdir()
    (data_dir / "projects.json").write_text(json.dumps(_base_payload()), encoding="utf-8")
    (data_dir / "manifest.json").write_text(
        json.dumps({"capture_date": "2026-12-05", "scope": "old", "sources": [], "counts": {}}),
        encoding="utf-8",
    )

    exit_code = enrich.main(data_dir=data_dir, kernel_csv=FIXTURES / "sample_kernel_seia.csv")

    assert exit_code == 0
    payload = json.loads((data_dir / "projects.json").read_text(encoding="utf-8"))
    manifest = json.loads((data_dir / "manifest.json").read_text(encoding="utf-8"))
    assert payload["columns"] == COLUMNS
    assert len(payload["rows"]) == 7
    assert manifest["counts"]["location_unvalidated"] == 5


def test_enriching_the_committed_dataset_covers_the_whole_kernel_inventory() -> None:
    """Every kernel project with a point ends up in the map dataset: validated, or flagged
    location_unvalidated. Runs on the real snapshot (committed, ADR-0019) and the real
    committed artefact."""
    kernel = load_kernel_inventory(KERNEL_CSV)
    payload: dict[str, object] = json.loads((enrich.DATA_DIR / "projects.json").read_text(encoding="utf-8"))

    merged = enrich.merge_kernel(payload, kernel)

    ids = {row[0] for row in _rows(merged)}
    kernel_ids = {project.expediente_id for project in kernel}
    assert kernel_ids <= ids
    assert ids >= PINNED_IDS


def test_enriching_the_committed_dataset_flags_only_the_kernel_only_rows() -> None:
    kernel = load_kernel_inventory(KERNEL_CSV)
    payload: dict[str, object] = json.loads((enrich.DATA_DIR / "projects.json").read_text(encoding="utf-8"))

    merged = enrich.merge_kernel(payload, kernel)
    counts = enrich.count_rows(merged)

    idx = COLUMNS.index("location_unvalidated")
    base_ids = {row[0] for row in _rows(payload)}
    # The committed artefact is already enriched, so the validated base is what the flag
    # itself states: rows not flagged came from the SEA's validated-location export.
    validated_ids = {row[0] for row in _rows(payload) if row[idx] is False}
    expected_unvalidated = len([p for p in kernel if p.expediente_id not in validated_ids])
    expected_new = len([p for p in kernel if p.expediente_id not in base_ids])
    assert counts["location_unvalidated"] == expected_unvalidated
    assert counts["total"] == len(base_ids) + expected_new
