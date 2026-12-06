"""Run an import: ``uv run python -m hif_db.importers <source> <path> [--dry-run]``.

Sources, in the order a fresh database needs them:

- ``territory``: the INE comuna layer, from the private data submodule
  (``data/seia/geodata/layers/ine/ine-comunas-2024.geojson``);
- ``seia-snapshot``: the SEIA inventory (``data/seed/seia/proyectos_seia.csv``); it matches comunas by
  name, so load the territory first.

The database comes from the usual ``DB_*`` settings. Re-running an unchanged source writes nothing.
"""

import argparse
import sys
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from hif_db.importers import seia_snapshot, territory
from hif_db.importing import Adapter, ImportRunError, run_import
from hif_db.models import DataSource
from hif_db.repositories import DataSourceRepository
from hif_db.repository import BaseRepository
from hif_db.service import DatabaseService, get_database_service


@dataclass(frozen=True)
class Source:
    adapter: Callable[[Path], Adapter]
    tables: Sequence[type[BaseRepository[Any]]]
    data_source: DataSource


SOURCES = {
    "territory": Source(territory.TerritoryAdapter, territory.TABLES, territory.SOURCE),
    "seia-snapshot": Source(seia_snapshot.SnapshotAdapter, seia_snapshot.TABLES, seia_snapshot.SOURCE),
}


def parse(argv: Sequence[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(prog="python -m hif_db.importers", description=(__doc__ or "").split("\n")[0])
    parser.add_argument("source", choices=sorted(SOURCES))
    parser.add_argument("path", type=Path)
    parser.add_argument("--dry-run", action="store_true", help="count what would change, write nothing")
    parser.add_argument("--batch-size", type=int, default=1_000)
    args = parser.parse_args(argv)
    if not args.path.is_file():
        parser.error(f"{args.path} is not a file")
    return args


def run(args: argparse.Namespace, db: DatabaseService) -> int:
    """Register the source (its licence and publisher), then import it. 0 on success, 1 if it stopped."""
    source = SOURCES[args.source]
    if not args.dry_run:
        with db.transaction() as session:
            DataSourceRepository(session).upsert_many([source.data_source])
    try:
        run_import(db, source.adapter(args.path), source.tables, batch_size=args.batch_size, dry_run=args.dry_run)
    except ImportRunError as exc:
        sys.stderr.write(f"error: {exc}\n")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(run(parse(sys.argv[1:]), get_database_service()))
