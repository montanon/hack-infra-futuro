"""ST5's real first ICSARA, split into observations keyed like the gold (``R1-C<chapter>-<NNN>``) (HIF-246).

The ICSARA numbers chapters ``1.``-``11.`` at the left margin and observations consecutively
(``1.``, ``2.``, ... across chapters) indented. Signature stamps and page footers are dropped.
Writes ``st5_icsara1.json`` to the scratch directory and checks the per-chapter counts against
the gold CSV. Run: ``uv run python -m scripts.precedentes.icsara_st5``.
"""

import csv
import re
import subprocess

from scripts.precedentes.common import GOLD_CSV, SEIA_DOCS, SUBJECT_ID, scratch, write_json

ICSARA_PDF = "evaluacion/040_Informe_consolidado_de_solicitud_de_aclaraciones_rectificaci/icsara-1.pdf"
CHAPTER = re.compile(r"^ {1,4}(\d{1,2})\.\s+\S")
OBSERVATION = re.compile(r"^ {3,9}(\d{1,3})\.\s+(\S.*)$")
NOISE = re.compile(r"Firmado Digitalmente|^\s*(Fecha|Razón|Lugar):|<footer|<QR>|^\s*\d+\s*$")


def gold_ids() -> list[str]:
    with GOLD_CSV.open(encoding="utf-8") as handle:
        return [row["obs_id"] for row in csv.DictReader(handle)]


def observations() -> dict[str, str]:
    pdf = SEIA_DOCS / SUBJECT_ID / ICSARA_PDF
    text = subprocess.run(["pdftotext", "-layout", str(pdf), "-"], capture_output=True, text=True, check=True).stdout
    chapter = 0
    expected = 1
    current: list[str] | None = None
    found: dict[tuple[int, int], list[str]] = {}
    for raw in text.replace("\x0c", "\n").splitlines():
        if NOISE.search(raw):
            continue
        heading = CHAPTER.match(raw)
        obs = OBSERVATION.match(raw)
        is_obs = bool(obs and int(obs.group(1)) == expected and chapter)
        if heading and not is_obs and int(heading.group(1)) in {chapter + 1, chapter + 2}:
            chapter = int(heading.group(1))
            current = None
            continue
        if obs and is_obs:
            current = [obs.group(2).strip()]
            found[(chapter, expected)] = current
            expected += 1
            continue
        if current is not None and raw.strip():
            current.append(raw.strip())
    # Gold ids carry the chapter and the observation's own consecutive number (R1-C2-042).
    return {
        f"R1-C{ch}-{n:03d}": " ".join(lines).split("<FIRMA")[0].strip()
        for (ch, n), lines in sorted(found.items(), key=lambda kv: kv[0][1])
    }


def main() -> None:
    obs = observations()
    gold = gold_ids()
    missing = [i for i in gold if i not in obs]
    extra = [i for i in obs if i not in set(gold)]
    print(f"parsed {len(obs)} observations; gold {len(gold)}; missing {missing}; extra {extra}")
    write_json(scratch("st5_icsara1.json"), obs)


if __name__ == "__main__":
    main()
