"""Orchestrate the map dataset build: locate the pipeline's data, join it, write the output.

Reads from the directory named by the ``SEIA_DATA_DIR`` environment variable, defaulting to
``data/seia`` (the private submodule of ADR-0014, usually not initialised locally). When that
directory is missing or does not hold the expected files — CI, or a teammate without access to
the private repo — this prints a clear message and exits ``0`` without writing anything; it never
fails the build for data most people cannot have (ADR-0014).
"""

import json
import os
from dataclasses import dataclass
from pathlib import Path

from scripts.map_dataset.geojson import load_project_points
from scripts.map_dataset.kml import extract_names
from scripts.map_dataset.pack import COLUMNS, Dataset, build_dataset
from scripts.map_dataset.snifa import load_enrichment

ROOT = Path(__file__).resolve().parents[2]
OUT_DIR = ROOT / "packages" / "map-data"

GEOJSON_RELPATH = Path("geodata/layers/sea/seia_proyectos.geojson")
KMZ_RELPATH = Path("geodata/raw/sea/seia_proyectos.kmz")
SNIFA_RELPATH = Path("geodata/raw/sma/UF_Instrumentos.csv")

SEA_ATTRIBUTION = "Servicio de Evaluación Ambiental, e-SEIA"
SMA_ATTRIBUTION = "Superintendencia del Medio Ambiente"
CAPTURE_DATE = "2026-12-05"  # geodata/SOURCES.md: "Checked 2026-12-05"


@dataclass(frozen=True)
class DataPaths:
    """The three source files this build needs, resolved under one data directory."""

    geojson: Path
    kmz: Path
    snifa_csv: Path

    def all_exist(self) -> bool:
        return self.geojson.is_file() and self.kmz.is_file() and self.snifa_csv.is_file()


def resolve_data_dir() -> Path:
    """Return the configured SEIA data directory, ``data/seia`` by default."""
    return Path(os.environ.get("SEIA_DATA_DIR", str(ROOT / "data" / "seia")))


def resolve_paths(data_dir: Path) -> DataPaths:
    return DataPaths(
        geojson=data_dir / GEOJSON_RELPATH,
        kmz=data_dir / KMZ_RELPATH,
        snifa_csv=data_dir / SNIFA_RELPATH,
    )


def build_manifest(dataset: Dataset) -> dict[str, object]:
    """Describe the dataset's provenance, licence and counts for the manifest file."""
    return {
        "capture_date": CAPTURE_DATE,
        "scope": (
            "Projects with a validated location only (the SEA's generarKMZ.php?validado=1 export, "
            "labelled 'Proyectos con información de localización validada' on the SEA's map search "
            "page), not every SEIA project."
        ),
        "sources": [
            {
                "file": str(GEOJSON_RELPATH),
                "publisher": "Servicio de Evaluación Ambiental",
                "licence": "No licence stated.",
                "attribution": SEA_ATTRIBUTION,
            },
            {
                "file": str(KMZ_RELPATH),
                "publisher": "Servicio de Evaluación Ambiental",
                "licence": "No licence stated.",
                "attribution": SEA_ATTRIBUTION,
            },
            {
                "file": str(SNIFA_RELPATH),
                "publisher": "Superintendencia del Medio Ambiente",
                "licence": "No licence text; datos.gob.cl: cc-nc",
                "attribution": SMA_ATTRIBUTION,
            },
        ],
        "counts": {
            "total": dataset.total,
            "with_comuna": dataset.with_comuna,
            "with_sector": dataset.with_sector,
            "with_year": dataset.with_year,
            "unknown_status": dataset.unknown_status,
        },
    }


def write_dataset(dataset: Dataset, out_dir: Path) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)

    payload = {
        "columns": COLUMNS,
        "comunas": dataset.comunas,
        "sectors": dataset.sectors,
        "rows": dataset.rows,
    }
    (out_dir / "projects.json").write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
    (out_dir / "manifest.json").write_text(
        json.dumps(build_manifest(dataset), ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )


def main() -> int:
    data_dir = resolve_data_dir()
    paths = resolve_paths(data_dir)
    if not paths.all_exist():
        print(
            f"SEIA data not available under {data_dir} (ADR-0014): "
            "nothing written. Set SEIA_DATA_DIR to a local clone of the private "
            "montanon/seia-benchmark-data repository to build the map dataset."
        )
        return 0

    points = load_project_points(paths.geojson)
    names = extract_names(paths.kmz)
    enrichment = load_enrichment(paths.snifa_csv)
    dataset = build_dataset(points, names, enrichment)
    write_dataset(dataset, OUT_DIR)
    print(f"wrote {dataset.total} projects to {OUT_DIR}")
    return 0
