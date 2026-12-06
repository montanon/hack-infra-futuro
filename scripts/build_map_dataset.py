"""Build the map's project dataset from the SEIA data pipeline.

Run as a module: ``uv run python -m scripts.build_map_dataset``.

Reads from the directory named by the ``SEIA_DATA_DIR`` environment variable, defaulting to
``data/seia`` — the private submodule of ADR-0014. It is not initialised in most checkouts; point
it at a local clone of ``montanon/seia-benchmark-data`` instead, e.g.::

    SEIA_DATA_DIR=/path/to/seia-benchmark-data uv run python -m scripts.build_map_dataset

When the directory is missing or incomplete, this prints a message and exits 0 without writing
anything (ADR-0014): that is the expected outcome in CI and for anyone without access to the
private repository, not an error.

Writes ``packages/map-data/projects.json`` (a compact, string-table-backed dataset; see
``scripts/map_dataset/pack.py`` for its shape) and ``packages/map-data/manifest.json``
(sources, licences, attribution and counts).
"""

import sys

from scripts.map_dataset.build import main

if __name__ == "__main__":
    sys.exit(main())
