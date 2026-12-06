"""The SEA's text for seeded ICSARA observations, from one of two private sources; neither is committed.

1. The round's own document in the private ``data/seia`` submodule (ADR-0014): one source per (expediente seia_id,
   ICSARA sequence) in ``OBSERVATION_TEXTS``, as a path relative to ``data/seia``.

   - An ICSARA (``.pdf``, or its ``pdftotext -layout`` output as ``.txt``) gives texts by observation number,
     split by ``icsara_text``.
   - A CSV with columns ``obs_id``, ``round``, ``text`` gives texts by observation key, for that round.

2. ``data/private/icsara_text.json``, written from (1) by ``export`` on a machine with the submodule:

       uv run python -m scripts.seia_replay.observation_text export [--data PATH] [--out PATH]

   It holds only the observation texts, by seia_id, sequence and observation number (or key, for a CSV round).
   It is git-ignored; ``.dockerignore`` lets it alone into the platform-api image, so the public seed run there
   (``scripts/seed_public.sh``, ``public.seed_public``) gives the deployed demo its text (``scripts/deploy.sh``
   exports it before building when the submodule is there).

Only a stored observation whose text is null gets one; no row is added. With neither source (a public clone, CI)
every text stays null and the seed goes on, with a note in the log; a PDF with no ``pdftotext`` is skipped too.
"""

import argparse
import csv
import json
import logging
import os
import shutil
import subprocess
import sys
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session
from sqlmodel import col

from hif_db.models import Icsara, Observation
from scripts.seia_replay.icsara_text import parse_observations

log = logging.getLogger(__name__)

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "data" / "seia"
# The export the image carries; HIF_ICSARA_TEXT points elsewhere (a test, a scratch run).
PRIVATE_TEXTS = Path(os.environ.get("HIF_ICSARA_TEXT", ROOT / "data" / "private" / "icsara_text.json"))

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


@dataclass(frozen=True)
class RoundTexts:
    """One round's observation texts: ``field`` says what ``texts`` is keyed by, "number" or "obs_key"."""

    field: str
    texts: Mapping[str, str]


def _from_export(private: Path, seia_id: str, sequence: int) -> RoundTexts | None:
    if not private.is_file():
        return None
    try:
        rounds = json.loads(private.read_text(encoding="utf-8"))["rounds"]
    except (OSError, ValueError, KeyError, TypeError) as error:
        log.warning("%s cannot be read (%s): no observation text from it", private, error)
        return None
    for entry in rounds:
        if entry.get("seia_id") == seia_id and entry.get("sequence") == sequence:
            return RoundTexts(entry["key"], entry["texts"])
    return None


def round_texts(
    seia_id: str,
    sequence: int,
    *,
    data: Path = DATA,
    private: Path = PRIVATE_TEXTS,
    sources: Mapping[tuple[str, int], str] = OBSERVATION_TEXTS,
) -> RoundTexts | None:
    """The round's texts from its document in ``data`` when it gives any, else from the export ``private``;
    None when neither has the round."""
    relative = sources.get((seia_id, sequence))
    if relative is not None:
        field, texts = read_texts(data, relative, sequence)
        if texts:
            return RoundTexts(field, texts)
    return _from_export(private, seia_id, sequence)


def fill_texts(
    session: Session,
    icsara: Icsara,
    seia_id: str,
    *,
    data: Path = DATA,
    private: Path = PRIVATE_TEXTS,
    sources: Mapping[tuple[str, int], str] = OBSERVATION_TEXTS,
) -> int:
    """Give the round's stored observations with a null text their text, from the submodule's document or the
    export; how many got one. Never adds a row nor overwrites a text; with no source, a log line and 0."""
    missing = session.scalars(
        select(Observation).where(col(Observation.icsara_id) == icsara.id, col(Observation.text).is_(None))
    ).all()
    if not missing:
        return 0
    found = round_texts(seia_id, icsara.sequence, data=data, private=private, sources=sources)
    if found is None:
        log.warning(
            "no observation text for %s round %d: no document in %s and no export at %s: texts stay null",
            seia_id,
            icsara.sequence,
            data,
            private,
        )
        return 0
    filled = 0
    for row in missing:
        text = found.texts.get(row.obs_key if found.field == "obs_key" else row.number, "").strip()
        if text:
            row.text = text
            filled += 1
    session.flush()
    return filled


def export(
    data: Path, out: Path, sources: Mapping[tuple[str, int], str] = OBSERVATION_TEXTS
) -> dict[tuple[str, int], int]:
    """Write every round's texts from the submodule to ``out``, observation texts only; texts per round.
    Writes nothing when no round has any, and removes an older ``out`` so a stale export never ships."""
    rounds = []
    counts: dict[tuple[str, int], int] = {}
    for (seia_id, sequence), relative in sorted(sources.items()):
        field, texts = read_texts(data, relative, sequence)
        texts = {key: body.strip() for key, body in texts.items() if body.strip()}
        counts[seia_id, sequence] = len(texts)
        if texts:
            rounds.append({"seia_id": seia_id, "sequence": sequence, "key": field, "texts": texts})
    if rounds:
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps({"rounds": rounds}, ensure_ascii=False, indent=0) + "\n", encoding="utf-8")
    else:
        out.unlink(missing_ok=True)
    return counts


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Export the SEA's ICSARA observation texts for the image.")
    commands = parser.add_subparsers(dest="command", required=True)
    command = commands.add_parser("export", help=f"write the texts from data/seia to {PRIVATE_TEXTS.name}")
    command.add_argument("--data", type=Path, default=DATA, help="the data/seia checkout")
    command.add_argument("--out", type=Path, default=PRIVATE_TEXTS)
    args = parser.parse_args(argv)
    counts = export(args.data, args.out)
    for (seia_id, sequence), count in counts.items():
        print(f"{seia_id} round {sequence}: {count} observation texts")
    if not any(counts.values()):
        print(f"no observation text in {args.data}: {args.out} not written")
        return 0
    print(f"wrote {args.out} ({args.out.stat().st_size} bytes)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
