"""The SEA's text for seeded ICSARA observations, from the round's own document in the private
``data/seia`` submodule (ADR-0014): one source per (expediente seia_id, ICSARA sequence), as a path
relative to ``data/seia``.

- An ICSARA (``.pdf``, or its ``pdftotext -layout`` output as ``.txt``) gives texts by observation
  number, split by ``icsara_text``.
- A CSV with columns ``obs_id``, ``round``, ``text`` gives texts by observation key, for that round.

Only a stored observation whose text is null gets one; no row is added. A public clone has no submodule:
a missing file leaves every text null, and a PDF with no ``pdftotext`` installed is skipped with a note.
The text is never committed to this repository; it lives in the submodule and in the database.
"""

import csv
import logging
import shutil
import subprocess
from collections.abc import Mapping
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session
from sqlmodel import col

from hif_db.models import Icsara, Observation
from scripts.seia_replay.icsara_text import parse_observations

log = logging.getLogger(__name__)

OBSERVATION_TEXTS: Mapping[tuple[str, int], str] = {
    # Línea HVDC Kimal - Lo Aguirre, ICSARA 1 (row 219 of its evaluation record): 1,698 numbered entries.
    ("2160211381", 1): (
        "docs/2160211381/evaluacion/219_Informe_consolidado_de_solicitud_de_aclaraciones_rectificaci/"
        "ae8_ICSARA_Estudio_de_Impacto_Ambiental_del_Proyecto_Linea_de_Transmision_Electrica_HVDC_Kimal_-_Lo_Aguirre.pdf"
    ),
    # Datacenter ST5: both rounds, transcribed by observation key.
    ("2161802015", 1): "gold/st5-icsara-observations.csv",
    ("2161802015", 2): "gold/st5-icsara-observations.csv",
}


def _document_text(path: Path) -> str | None:
    if path.suffix.lower() != ".pdf":
        return path.read_text(encoding="utf-8")
    if shutil.which("pdftotext") is None:
        log.warning("pdftotext is not installed: observation texts from %s are skipped", path.name)
        return None
    result = subprocess.run(["pdftotext", "-layout", str(path), "-"], capture_output=True, text=True, check=False)
    if result.returncode != 0:
        log.warning("pdftotext failed on %s: %s", path.name, result.stderr.strip())
        return None
    return result.stdout


def read_texts(data: Path, relative: str, sequence: int) -> tuple[str, dict[str, str]]:
    """("number" or "obs_key", texts keyed by it); no texts when the file is not there or cannot be read."""
    path = data / relative
    if path.suffix.lower() == ".csv":
        if not path.is_file():
            return "obs_key", {}
        with path.open(encoding="utf-8", newline="") as handle:
            rows = csv.DictReader(handle)
            return "obs_key", {r["obs_id"]: r["text"] for r in rows if r["round"] == str(sequence)}
    text = _document_text(path) if path.is_file() else None
    if text is None:
        return "number", {}
    return "number", {str(number): body for number, body in parse_observations(text).items()}


def fill_texts(session: Session, icsara: Icsara, data: Path, relative: str | None) -> int:
    """Give the round's stored observations with a null text their text from ``relative``; how many got one."""
    if relative is None:
        return 0
    missing = session.scalars(
        select(Observation).where(col(Observation.icsara_id) == icsara.id, col(Observation.text).is_(None))
    ).all()
    if not missing:
        return 0
    field, texts = read_texts(data, relative, icsara.sequence)
    filled = 0
    for row in missing:
        text = texts.get(row.obs_key if field == "obs_key" else row.number, "").strip()
        if text:
            row.text = text
            filled += 1
    session.flush()
    return filled
