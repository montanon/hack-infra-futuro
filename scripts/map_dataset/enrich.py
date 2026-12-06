"""Merge kernel-only projects into the committed map dataset (HIF-167's fallback route).

``make map-data`` regenerates ``packages/map-data`` from the private SEIA pipeline
(``SEIA_DATA_DIR``, ADR-0014), which most checkouts do not have. This module is the documented
alternative: it takes the **committed** ``projects.json`` as the validated base — that artefact
was itself produced by the pipeline — and merges the kernel inventory rows the SEA's
validated-location export lacks, flagged ``location_unvalidated``, recomputing the manifest's
counts and rewriting its scope and sources so the mixed provenance is stated honestly.

The merge logic is the same :func:`scripts.map_dataset.pack.kernel_row` the pipeline build uses,
so once the pipeline is available ``make map-data`` produces the same shape natively and the
two routes never diverge. Re-running is idempotent: existing rows are keyed by id and kernel
rows are never duplicated.

Run as a module: ``uv run python -m scripts.enrich_map_dataset_kernel`` (or ``make
map-data-enrich``).
"""

import json
from pathlib import Path
from typing import cast

from scripts.map_dataset.build import CAPTURE_DATE, KERNEL_CSV, KERNEL_SOURCE, scope_text
from scripts.map_dataset.kernel import KERNEL_SNAPSHOT_DATE, KernelProject, load_kernel_inventory
from scripts.map_dataset.pack import COLUMNS, Row, kernel_row

ROOT = Path(__file__).resolve().parents[2]
DATA_DIR = ROOT / "packages" / "map-data"


def _rows_of(payload: dict[str, object]) -> list[Row]:
    """The payload's rows, typed: ``merge_kernel``'s column check is what makes the cast honest."""
    raw = cast("list[Row]", payload["rows"])
    return [list(row) for row in raw]


def merge_kernel(payload: dict[str, object], kernel: list[KernelProject]) -> dict[str, object]:
    """Return the payload with every kernel-only project appended, flagged unvalidated.

    Rows already carrying the flag keep it (re-running is idempotent); rows of the pre-merge
    layout gain ``False`` — they came from the validated export. Raises ``ValueError`` when the
    payload's columns are neither the pre-merge nor the current layout: a shape this module
    cannot explain must fail loudly, never be silently mis-read.
    """
    columns = payload.get("columns")
    base_columns = COLUMNS[:-1]
    if columns not in (base_columns, COLUMNS):
        raise ValueError(f"unexpected columns in the committed dataset: {columns!r}")
    rows = _rows_of(payload)

    enriched: list[Row] = [[*row, False] if len(row) == len(base_columns) else row for row in rows]
    existing = {row[0] for row in rows}
    for project in kernel:
        if project.expediente_id in existing:
            continue
        enriched.append(kernel_row(project))

    return {
        "columns": COLUMNS,
        "comunas": payload["comunas"],
        "sectors": payload["sectors"],
        "rows": enriched,
    }


def count_rows(payload: dict[str, object]) -> dict[str, int]:
    """Recompute every manifest count from the rows themselves, so the manifest never claims
    what the data does not hold."""
    idx = {name: i for i, name in enumerate(COLUMNS)}
    rows = cast("list[Row]", payload["rows"])  # a payload that passed merge_kernel's column check
    counts = {
        "total": 0,
        "with_comuna": 0,
        "with_sector": 0,
        "with_year": 0,
        "unknown_status": 0,
        "location_suspect": 0,
        "location_unvalidated": 0,
    }
    for row in rows:
        counts["total"] += 1
        counts["with_comuna"] += row[idx["comuna"]] is not None
        counts["with_sector"] += row[idx["sector"]] is not None
        counts["with_year"] += row[idx["year"]] is not None
        counts["unknown_status"] += row[idx["status"]] is None
        counts["location_suspect"] += row[idx["location_suspect"]] is True
        counts["location_unvalidated"] += row[idx["location_unvalidated"]] is True
    return counts


def enrich_manifest(manifest: dict[str, object], counts: dict[str, int]) -> dict[str, object]:
    """Rewrite the manifest for the merged dataset: same pipeline provenance plus the kernel
    snapshot, recomputed counts, and the mixed-coverage scope text the pipeline build uses."""
    # The committed manifest carries the pipeline's provenance entries (dicts with a "file").
    previous = cast("list[dict[str, str]]", manifest["sources"])
    sources = [dict(source) for source in previous if source["file"] != KERNEL_SOURCE["file"]]
    sources.append(dict(KERNEL_SOURCE))
    return {
        "capture_date": CAPTURE_DATE,
        "kernel_snapshot_date": KERNEL_SNAPSHOT_DATE,
        "scope": scope_text(),
        "sources": sources,
        "counts": counts,
    }


def main(data_dir: Path = DATA_DIR, kernel_csv: Path = KERNEL_CSV) -> int:
    projects_file = data_dir / "projects.json"
    manifest_file = data_dir / "manifest.json"
    payload: dict[str, object] = json.loads(projects_file.read_text(encoding="utf-8"))
    manifest: dict[str, object] = json.loads(manifest_file.read_text(encoding="utf-8"))

    kernel = load_kernel_inventory(kernel_csv)
    merged = merge_kernel(payload, kernel)
    counts = count_rows(merged)

    projects_file.write_text(json.dumps(merged, ensure_ascii=False), encoding="utf-8")
    manifest_file.write_text(
        json.dumps(enrich_manifest(manifest, counts), ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    print(
        f"enriched {data_dir}: {counts['total']} projects "
        f"({counts['location_unvalidated']} flagged location_unvalidated)"
    )
    return 0
