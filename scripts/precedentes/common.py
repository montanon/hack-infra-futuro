"""Paths and constants shared by the HIF-246 precedent scripts ("Prueba ciega ST5").

Everything private (the ST5 DIA text, raw model output) lives in a scratch directory outside the
repository, given by ``HIF_PRECEDENTES_SCRATCH``; nothing in it is ever committed (ADR-0014).
"""

import json
import os
from pathlib import Path
from typing import Any

REPO = Path(__file__).resolve().parents[2]
SEED_CSV = REPO / "data/seed/seia/proyectos_seia.csv"
PROBLEMS_DIR = REPO / "packages/similares/hif_similares/data/problems"
EXPEDIENTES_DIR = REPO / "packages/similares/hif_similares/data/expedientes"
GOLD_CSV = REPO / ".agents/skills/corpus/seia/gold/st5-icsara1.csv"
FIXTURE = REPO / "apps/platform/web/src/features/precedents/fixture.json"

SUBJECT_ID = "2161802015"  # Datacenter ST5 (Pudahuel, DIA)
PRECEDENT_ID = "2155167505"  # Data Center SCL02-SCL03, the one comparable with a mined first ICSARA

# The private SEIA document tree (git-ignored submodule in the main checkout).
SEIA_DOCS = Path(
    os.environ.get(
        "HIF_SEIA_DOCS",
        str(REPO / "data/seia/docs"),
    )
)


def scratch(name: str) -> Path:
    """A file in the private scratch directory (``HIF_PRECEDENTES_SCRATCH``, required)."""
    root = os.environ.get("HIF_PRECEDENTES_SCRATCH")
    if not root:
        msg = "set HIF_PRECEDENTES_SCRATCH to a private directory outside the repository"
        raise SystemExit(msg)
    path = Path(root)
    path.mkdir(parents=True, exist_ok=True)
    return path / name


def read_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def write_json(path: Path, data: object) -> None:
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
