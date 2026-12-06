"""Extract sectioned text from a DIA/EIA chapter PDF (HIF-36 spike, ADR-0014).

Offline mining tool: given a PDF path, run ``pdftotext -layout``, split the text
into numbered sections (``1.2`` / ``1.2.3``) with the 1-based page where each
section starts, and print JSON to stdout. Chapters of a DIA are filed as one PDF
per chapter, so the numbering inside a chapter PDF is stable (``1.x`` in chapter
1, and so on).

Missing input is a clean skip, never a failure (ADR-0014): when the file does not
exist — typically because the private ``data/seia`` submodule was not checked out
— or when ``pdftotext`` is not installed, the script prints a note and exits 0,
so CI and clones without the submodule keep working. A corrupt PDF or a real
extraction error exits 1.

Usage::

    python scripts/dia_text_extract.py path/to/capitulo.pdf [--output out.json]
"""

import argparse
import json
import re
import shutil
import subprocess
import sys
from dataclasses import dataclass, field
from pathlib import Path

# Numbered headings in a chapter body: ``1.5 ANTECEDENTES GENERALES`` or
# ``1.6.3 Superficies del Proyecto``; some chapters add a dot (``10.1.``).
# Table-of-contents lines carry dot leaders (``.......``) and are filtered out
# before this regex is applied. Chapters whose headings carry no numbers at all
# (e.g. ST5's chapter 3) fall back to a single front-matter section.
HEADING_RE = re.compile(r"^\s*(\d+\.\d+(?:\.\d+)?)\.?\s+([A-ZÁÉÍÓÚÑÜ][^\n]{1,140}?)\s*$")
DOT_LEADERS_RE = re.compile(r"\.{4,}")
FRONT_MATTER_ID = "0"


@dataclass
class Section:
    """One numbered section of a chapter, with the pages it spans."""

    section_id: str
    title: str
    page_start: int
    page_end: int
    text: str = field(repr=False)

    @property
    def char_count(self) -> int:
        return len(self.text)


def _pdftotext(pdf_path: Path) -> str:
    """Return the PDF's text with layout preserved; raise on extraction errors."""
    result = subprocess.run(
        ["pdftotext", "-layout", str(pdf_path), "-"],
        capture_output=True,
        text=True,
        check=False,
    )
    if result.returncode != 0:
        msg = f"pdftotext failed on {pdf_path}: {result.stderr.strip()}"
        raise RuntimeError(msg)
    return result.stdout


def split_pages(text: str) -> list[str]:
    """Split pdftotext output into pages (form-feed separated), 1-based by index + 1."""
    pages = text.split("\x0c")
    # pdftotext ends the output with a trailing form feed; drop the empty tail.
    if pages and not pages[-1].strip():
        pages.pop()
    return pages


def extract_sections(text: str) -> list[Section]:
    """Split chapter text into numbered sections, each with its start page.

    A heading is a line numbered ``N.M`` or ``N.M.K`` whose title starts uppercase
    and that is not a table-of-contents entry (no dot leaders). Text before the
    first heading is kept as a front-matter section with id ``0``.
    """
    pages = split_pages(text)
    flat_lines: list[str] = []
    offsets: list[int] = []  # flat line index where each page starts
    # Every section id appears twice: once in the table of contents, once in the
    # body. Dot leaders catch most TOC entries, but long TOC titles wrap onto a
    # second line and the first line carries no dots — so keep the LAST
    # occurrence of each id, which is the body heading.
    last_occurrence: dict[str, tuple[str, int, int]] = {}  # id -> (title, page, flat offset)
    for page_no, page in enumerate(pages, start=1):
        offsets.append(len(flat_lines))
        for line in page.splitlines():
            flat_lines.append(line)
            match = HEADING_RE.match(line)
            if match and not DOT_LEADERS_RE.search(line):
                last_occurrence[match.group(1)] = (match.group(2), page_no, len(flat_lines) - 1)

    headings = sorted(
        [(sid, title, page, offset) for sid, (title, page, offset) in last_occurrence.items()],
        key=lambda h: h[3],
    )

    if not headings:
        return [
            Section(
                section_id=FRONT_MATTER_ID,
                title="(no numbered sections found)",
                page_start=1,
                page_end=len(pages),
                text="\n".join(flat_lines).strip(),
            )
        ]

    sections: list[Section] = []
    bounds = [h[3] for h in headings] + [len(flat_lines)]
    if bounds[0] > 0:
        front = "\n".join(flat_lines[: bounds[0]]).strip()
        if front:
            sections.append(
                Section(
                    section_id=FRONT_MATTER_ID,
                    title="(front matter)",
                    page_start=1,
                    page_end=headings[0][2],
                    text=front,
                )
            )
    for i, (section_id, title, page_no, start) in enumerate(headings):
        end = bounds[i + 1]
        body = "\n".join(flat_lines[start:end]).strip()
        end_page = len(pages)
        for page_no_scan in range(len(pages), 0, -1):
            if offsets[page_no_scan - 1] < end:
                end_page = page_no_scan
                break
        sections.append(Section(section_id=section_id, title=title, page_start=page_no, page_end=end_page, text=body))
    return sections


def extract_pdf(pdf_path: Path) -> dict[str, object]:
    """Extract one PDF into a JSON-ready dict of sections with page numbers."""
    text = _pdftotext(pdf_path)
    sections = extract_sections(text)
    return {
        "source": pdf_path.name,
        "pages": len(split_pages(text)),
        "sections": [
            {
                "id": s.section_id,
                "title": s.title,
                "page_start": s.page_start,
                "page_end": s.page_end,
                "chars": s.char_count,
                "text": s.text,
            }
            for s in sections
        ],
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0] if __doc__ else None)
    parser.add_argument("pdf", type=Path, help="Path to the chapter PDF to extract")
    parser.add_argument("--output", type=Path, default=None, help="Write JSON here instead of stdout")
    args = parser.parse_args(argv)

    if not args.pdf.is_file():
        print(f"dia-text-extract: {args.pdf} not found; skipping (ADR-0014)", file=sys.stderr)
        return 0
    if shutil.which("pdftotext") is None:
        print("dia-text-extract: pdftotext not installed; skipping", file=sys.stderr)
        return 0

    try:
        payload = extract_pdf(args.pdf)
    except RuntimeError as exc:
        print(f"dia-text-extract: {exc}", file=sys.stderr)
        return 1

    out = json.dumps(payload, ensure_ascii=False, indent=2) + "\n"
    if args.output:
        args.output.write_text(out, encoding="utf-8")
        print(f"dia-text-extract: wrote {args.output}")
    else:
        sys.stdout.write(out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
