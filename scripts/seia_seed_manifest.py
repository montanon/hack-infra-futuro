"""Build or check ``data/seed/seia/manifest.json``: bytes, SHA-256 and record count of every seed file.

The seed files are an unmodified snapshot (docs/data/seia-seed.md). The manifest makes any edit
visible: ``tests/seed/test_seia_seed.py`` fails when a file and its manifest entry disagree.

    uv run python -m scripts.seia_seed_manifest          # rewrite the manifest
    uv run python -m scripts.seia_seed_manifest --check  # exit 1 when it is stale
"""

import argparse
import csv
import hashlib
import json
import sys
from pathlib import Path
from typing import Any

SEED_DIR = Path(__file__).resolve().parents[1] / "data" / "seed" / "seia"
MANIFEST = SEED_DIR / "manifest.json"


def count_records(path: Path) -> int | None:
    """Rows of a CSV, features of a GeoJSON, items of a JSON list; None for a JSON object."""
    if path.suffix == ".csv":
        with path.open(newline="", encoding="utf-8") as handle:
            return sum(1 for _ in csv.DictReader(handle))
    if path.suffix in {".json", ".geojson"}:
        document = json.loads(path.read_text(encoding="utf-8"))
        if isinstance(document, dict) and isinstance(document.get("features"), list):
            return len(document["features"])
        return len(document) if isinstance(document, list) else None
    return None


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def build_manifest(seed_dir: Path = SEED_DIR) -> dict[str, Any]:
    files = sorted(p for p in seed_dir.rglob("*") if p.is_file() and p.name != MANIFEST.name)
    return {
        "files": [
            {
                "path": p.relative_to(seed_dir).as_posix(),
                "bytes": p.stat().st_size,
                "sha256": sha256(p),
                "records": count_records(p),
            }
            for p in files
        ]
    }


def render(manifest: dict[str, Any]) -> str:
    return json.dumps(manifest, indent=2, ensure_ascii=False) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0] if __doc__ else None)
    parser.add_argument(
        "--check", action="store_true", help="exit 1 when the manifest is stale instead of rewriting it"
    )
    args = parser.parse_args(argv)
    expected = render(build_manifest())
    if args.check:
        current = MANIFEST.read_text(encoding="utf-8") if MANIFEST.is_file() else ""
        if current != expected:
            print(f"{MANIFEST} is stale: run `uv run python -m scripts.seia_seed_manifest`", file=sys.stderr)
            return 1
        return 0
    MANIFEST.write_text(expected, encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
