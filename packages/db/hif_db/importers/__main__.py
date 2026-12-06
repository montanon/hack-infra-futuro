"""Run an import: ``uv run python -m hif_db.importers <source> <path> [--dry-run]``.

Sources, in the order a fresh database needs them:

- ``territory``: the INE comuna layer, from the private data submodule
  (``data/seia/geodata/layers/ine/ine-comunas-2024.geojson``);
- ``comuna-alias``: the curated comuna name variants (``data/seed/territory/comuna_aliases.csv``);
- ``seia-snapshot``: the SEIA inventory (``data/seed/seia/proyectos_seia.csv``); it matches comunas by
  name and alias, so load the territory and the aliases first;
- ``seia-document-types`` and ``seia-organizations``: the curated e-SEIA labels and agencies
  (``data/seed/reference/``);
- ``seia-expediente``: a seed expediente's document index
  (``data/seed/seia/expedientes/expediente_<id>_documentos.csv``), after the snapshot and both of the above.

The database comes from the usual ``DB_*`` settings. Each run is recorded with its source (licence,
publisher), its records and the rows they produced (``hif_db.provenance``). Re-running an unchanged
source writes nothing.
"""

import argparse
import sys
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from hif_db.importers import comuna_alias, seia_expediente, seia_reference, seia_snapshot, territory
from hif_db.importing import Adapter, ImportRunError, run_import
from hif_db.models import DataSource
from hif_db.provenance import DbProvenance
from hif_db.repository import BaseRepository
from hif_db.service import DatabaseService, get_database_service


@dataclass(frozen=True)
class Source:
    adapter: Callable[[Path], Adapter]
    tables: Sequence[type[BaseRepository[Any]]]
    data_source: DataSource


SOURCES = {
    "territory": Source(territory.TerritoryAdapter, territory.TABLES, territory.SOURCE),
    "comuna-alias": Source(comuna_alias.ComunaAliasAdapter, comuna_alias.TABLES, comuna_alias.SOURCE),
    "seia-snapshot": Source(seia_snapshot.SnapshotAdapter, seia_snapshot.TABLES, seia_snapshot.SOURCE),
    "seia-document-types": Source(
        seia_reference.DocumentTypeAdapter, seia_reference.DOCUMENT_TYPE_TABLES, seia_reference.SOURCE
    ),
    "seia-organizations": Source(
        seia_reference.OrganizationAdapter, seia_reference.ORGANIZATION_TABLES, seia_reference.SOURCE
    ),
    "seia-expediente": Source(seia_expediente.ExpedienteAdapter.at, seia_expediente.TABLES, seia_expediente.SOURCE),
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
    """Import the source, recording the run's provenance. 0 on success, 1 if it stopped."""
    source = SOURCES[args.source]
    provenance = DbProvenance(source.data_source, source.tables)
    try:
        run_import(
            db,
            source.adapter(args.path),
            source.tables,
            batch_size=args.batch_size,
            dry_run=args.dry_run,
            provenance=provenance,
        )
    except ImportRunError as exc:
        sys.stderr.write(f"error: {exc}\n")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(run(parse(sys.argv[1:]), get_database_service()))
