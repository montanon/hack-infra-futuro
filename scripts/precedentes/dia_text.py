"""ST5's original DIA as a RoundOneRequest-like list of {chapter, text}, in the private scratch dir (HIF-246).

Reads the chapter PDFs from the private SEIA tree (``HIF_SEIA_DOCS``), runs ``pdftotext -layout``
with ``[página N]`` markers, and removes repeated headers and copied passages with the evaluator's
own ``dedupe_filing``. The output (``st5_filing.json``) is private: never commit it (ADR-0014).
Run: ``uv run python -m scripts.precedentes.dia_text``.
"""

import re
import subprocess
from pathlib import Path

from platform_api.services.seia_evaluator.evaluation_contracts import FilingSection
from platform_api.services.seia_evaluator.filing_dedupe import CHARACTERS_PER_TOKEN, dedupe_filing
from scripts.precedentes.common import SEIA_DOCS, SUBJECT_ID, scratch, write_json

DIA_DIR = "evaluacion/002_Declaración_de_impacto_ambiental_DIA"
CHAPTER_FILE = re.compile(r"_Cap_(\d+)\._(.+)\.pdf$")
# Keep the whole input well under the model's window: ~250k tokens.
MAX_CHARACTERS = 250_000 * CHARACTERS_PER_TOKEN
_SPACES = re.compile(r"[ \t]{2,}")


def _pages(pdf: Path) -> str:
    out = subprocess.run(["pdftotext", "-layout", str(pdf), "-"], capture_output=True, text=True, check=True).stdout
    pages = out.split("\x0c")
    if pages and not pages[-1].strip():
        pages.pop()
    parts = []
    for number, page in enumerate(pages, start=1):
        lines = [_SPACES.sub(" ", line).strip() for line in page.splitlines()]
        parts.append(f"[página {number}]\n" + "\n".join(line for line in lines if line))
    return "\n".join(parts)


def filing() -> list[FilingSection]:
    folder = SEIA_DOCS / SUBJECT_ID / DIA_DIR
    chapters = []
    for pdf in folder.glob("*.pdf"):
        match = CHAPTER_FILE.search(pdf.name)
        if match:
            number = int(match.group(1))
            title = match.group(2).replace("_", " ")
            chapters.append((number, FilingSection(chapter=f"Cap. {number}. {title}", text=_pages(pdf))))
    chapters.sort(key=lambda item: item[0])
    deduped, counts = dedupe_filing([section for _, section in chapters])
    print(f"dedupe: {counts}")
    return deduped


def main() -> None:
    sections = filing()
    total = sum(len(s.text) for s in sections)
    for section in sections:
        print(f"{len(section.text):>8}  {section.chapter}")
    print(f"total {total} chars ≈ {total // CHARACTERS_PER_TOKEN} tokens")
    if total > MAX_CHARACTERS:
        msg = f"filing is {total} characters, over {MAX_CHARACTERS}"
        raise SystemExit(msg)
    write_json(scratch("st5_filing.json"), [s.model_dump() for s in sections])


if __name__ == "__main__":
    main()
