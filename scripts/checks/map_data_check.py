"""The committed map dataset matches the code that writes it and the code that reads it.

``packages/map-data/projects.json`` is generated (``make map-data``, which skips cleanly when
the private ``data/seia`` submodule is absent — ADR-0014) and committed. Like
``check-api-drift`` for the OpenAPI types (hard rule 5), this fails when the artefact and the
code drift apart: the column order written by ``scripts/map_dataset/pack.py`` must equal the
committed payload's ``columns`` and the list the frontend loader
(``apps/platform/web/src/map/dataset.ts``) validates against, and the manifest's counts must
match the payload's rows. It needs no submodule: it reads the committed artefact.
"""

import json
import re
import sys
from pathlib import Path

from scripts.map_dataset.pack import COLUMNS

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "packages" / "map-data"
LOADER = ROOT / "apps" / "platform" / "web" / "src" / "map" / "dataset.ts"
TS_COLUMNS = re.compile(r"const COLUMNS = \[(.*?)\] as const", re.DOTALL)
TS_STRING = re.compile(r'"([^"]+)"')


def check(data: Path = DATA, loader: Path = LOADER) -> list[str]:
    errors: list[str] = []
    projects_file = data / "projects.json"
    manifest_file = data / "manifest.json"
    if not projects_file.is_file() or not manifest_file.is_file():
        return ["packages/map-data is incomplete: run `make map-data` with SEIA_DATA_DIR set"]

    payload = json.loads(projects_file.read_text(encoding="utf-8"))
    if payload.get("columns") != COLUMNS:
        errors.append(
            "projects.json columns do not match scripts/map_dataset/pack.py COLUMNS — regenerate with `make map-data`"
        )

    manifest = json.loads(manifest_file.read_text(encoding="utf-8"))
    total = manifest.get("counts", {}).get("total")
    rows = len(payload.get("rows", []))
    if total != rows:
        errors.append(f"manifest counts.total is {total} but projects.json holds {rows} rows")

    match = TS_COLUMNS.search(loader.read_text(encoding="utf-8"))
    ts_columns = TS_STRING.findall(match.group(1)) if match else []
    if ts_columns != COLUMNS:
        errors.append(
            "dataset.ts COLUMNS do not match scripts/map_dataset/pack.py COLUMNS — "
            "the loader would reject the regenerated payload"
        )
    return errors


def main() -> int:
    errors = check()
    for e in errors:
        print(f"map-data: {e}")
    if not errors:
        print("map-data: ok")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
