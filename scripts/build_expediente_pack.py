"""Rebuild the committed expediente artifacts from the private SEIA corpus.

Run as a module: ``uv run python -m scripts.build_expediente_pack`` (``make expediente-pack``).

Reads from the directory named by the ``SEIA_DATA_DIR`` environment variable, defaulting to
``data/seia`` — the private submodule of ADR-0014. When the directory is missing or incomplete,
this prints a message and exits 0 without writing anything: that is the expected outcome in CI
and for anyone without access to the private repository, not an error.

Writes the artifacts under ``packages/similares/hif_similares/data``.
"""

import sys
from pathlib import Path

import hif_similares
from scripts.expediente_pack.build import build_all

DATA_DIR = Path(hif_similares.__file__).resolve().parent / "data"


def main() -> int:
    """Build the expediente artifacts into the package data dir; print the outcome."""
    code = build_all(DATA_DIR)
    print(f"expediente-pack: exit {code} (artifacts under {DATA_DIR})")
    return code


if __name__ == "__main__":
    sys.exit(main())
