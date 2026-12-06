"""Merge kernel-only SEIA projects into the committed map dataset (HIF-167).

Run as a module: ``uv run python -m scripts.enrich_map_dataset_kernel``.

The fallback route for regenerating ``packages/map-data`` when the private SEIA pipeline
(``SEIA_DATA_DIR``, ADR-0014) is not available: the committed ``projects.json`` is the validated
base and the kernel inventory (``data/seed/seia/proyectos_seia.csv``, ADR-0019 — the file
``make import-seed`` loads into the kernel DB) contributes the rows the SEA's validated-location
export lacks, flagged ``location_unvalidated``. When the pipeline is available, ``make map-data``
produces the same merge natively. See :mod:`scripts.map_dataset.enrich`.
"""

import sys

from scripts.map_dataset.enrich import main

if __name__ == "__main__":
    sys.exit(main())
