"""The expediente-pack builder.

Reads the private corpus from the directory named by ``SEIA_DATA_DIR`` (default ``data/seia``,
the private submodule of ADR-0014) and writes the committed artifacts under
``hif_similares/data``. Without the private data it writes nothing and returns 0: that is the
expected outcome in CI and for anyone without access, not an error.

Stub until the expediente-pack task implements it: with data present it refuses to run.
"""

import os
from pathlib import Path

DEFAULT_DATA_DIR = Path("data/seia")


def build_all(out_dir: Path) -> int:
    """Write the expediente artifacts into ``out_dir``; 0 on success or clean skip, 1 on error."""
    del out_dir  # the stub never writes; the implementation will
    data_dir = Path(os.environ.get("SEIA_DATA_DIR", str(DEFAULT_DATA_DIR)))
    if not (data_dir / "manifests").is_dir():
        print(f"expediente-pack: no manifests under {data_dir}; nothing written (ADR-0014)")
        return 0
    print("expediente-pack: the builder is not implemented yet")
    return 1
