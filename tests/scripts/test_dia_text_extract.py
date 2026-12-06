"""Tests for the DIA/EIA section extractor (HIF-36). No real expediente content."""

import json
import shutil
from pathlib import Path

import pytest

from scripts.dia_text_extract import extract_pdf, extract_sections, main, split_pages

PAGE = "\x0c"


def _chapter_text() -> str:
    toc = (
        "    1.1     INTRODUCCION .................................. 3\n"
        "    1.2     PARTES Y OBRAS ................................ 4\n"
    )
    body_p1 = toc + "Capitulo de prueba\n"
    body_p2 = "    1.1     INTRODUCCION\nEste capitulo describe el proyecto.\n"
    body_p3 = "    1.2     PARTES Y OBRAS\nObras temporales y permanentes.\n"
    return PAGE.join([body_p1, body_p2, body_p3]) + PAGE


def test_missing_file_skips_cleanly(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    rc = main([str(tmp_path / "no-existe.pdf")])
    assert rc == 0
    assert "skipping (ADR-0014)" in capsys.readouterr().err


def test_missing_pdftotext_skips_cleanly(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    pdf = tmp_path / "capitulo.pdf"
    pdf.write_bytes(b"%PDF-1.4\n")
    monkeypatch.setattr(shutil, "which", lambda _name: None)
    rc = main([str(pdf)])
    assert rc == 0
    assert "pdftotext not installed; skipping" in capsys.readouterr().err


def test_sections_carry_start_page_and_ignore_toc() -> None:
    sections = extract_sections(_chapter_text())
    by_id = {s.section_id: s for s in sections}
    assert set(by_id) == {"0", "1.1", "1.2"}
    assert by_id["1.1"].page_start == 2
    assert by_id["1.2"].page_start == 3
    assert by_id["1.1"].page_end == 2  # its own text ends before 1.2's heading on page 3
    assert "describe el proyecto" in by_id["1.1"].text
    assert "....." not in by_id["1.1"].text  # TOC lines stay in front matter


def test_document_without_numbered_sections_is_one_front_matter_section() -> None:
    sections = extract_sections("Texto sin numeracion" + PAGE)
    assert len(sections) == 1
    assert sections[0].section_id == "0"
    assert sections[0].page_start == 1


def test_split_pages_drops_trailing_form_feed() -> None:
    assert len(split_pages("a\x0cb\x0c")) == 2


def _write_minimal_pdf(path: Path, pages: list[list[str]]) -> None:
    """Write a tiny but valid PDF: one Helvetica line per entry, one page per list."""
    objects: list[bytes] = []
    n_pages = len(pages)
    font_obj = 3 + 2 * n_pages
    kids = " ".join(f"{3 + 2 * i} 0 R" for i in range(n_pages))
    objects.append(b"<< /Type /Catalog /Pages 2 0 R >>")
    objects.append(f"<< /Type /Pages /Kids [{kids}] /Count {n_pages} >>".encode())
    for i, lines in enumerate(pages):
        content_obj = 4 + 2 * i
        objects.append(
            (
                f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
                f"/Resources << /Font << /F1 {font_obj} 0 R >> >> /Contents {content_obj} 0 R >>"
            ).encode()
        )
        stream_parts = []
        y = 720
        for line in lines:
            stream_parts.append(f"BT /F1 12 Tf 72 {y} Td ({line}) Tj ET")
            y -= 16
        stream = "\n".join(stream_parts).encode("ascii")
        objects.append(b"<< /Length " + str(len(stream)).encode() + b" >>\nstream\n" + stream + b"\nendstream")
    objects.append(b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>")

    out = bytearray(b"%PDF-1.4\n")
    offsets = [0]
    for i, obj in enumerate(objects, start=1):
        offsets.append(len(out))
        out += f"{i} 0 obj\n".encode() + obj + b"\nendobj\n"
    xref_at = len(out)
    size = len(objects) + 1
    out += f"xref\n0 {size}\n".encode()
    out += b"0000000000 65535 f \n"
    for off in offsets[1:]:
        out += f"{off:010d} 00000 n \n".encode()
    out += f"trailer\n<< /Size {size} /Root 1 0 R >>\nstartxref\n{xref_at}\n%%EOF\n".encode()
    path.write_bytes(bytes(out))


@pytest.mark.skipif(shutil.which("pdftotext") is None, reason="pdftotext not installed")
def test_extract_pdf_on_synthetic_pdf(tmp_path: Path) -> None:
    pdf = tmp_path / "capitulo.pdf"
    _write_minimal_pdf(
        pdf,
        pages=[
            ["1.1 ANTECEDENTES GENERALES", "Texto de la primera seccion."],
            ["1.2 LOCALIZACION DEL PROYECTO", "Texto de la segunda seccion."],
        ],
    )
    payload = extract_pdf(pdf)
    assert payload["pages"] == 2
    sections = payload["sections"]
    assert isinstance(sections, list)
    first = next(s for s in sections if s["id"] == "1.1")
    second = next(s for s in sections if s["id"] == "1.2")
    assert first["page_start"] == 1
    assert second["page_start"] == 2
    assert "primera seccion" in first["text"]


@pytest.mark.skipif(shutil.which("pdftotext") is None, reason="pdftotext not installed")
def test_main_writes_json_output(tmp_path: Path) -> None:
    pdf = tmp_path / "capitulo.pdf"
    _write_minimal_pdf(pdf, pages=[["1.1 INTRODUCCION", "Contenido."]])
    out = tmp_path / "out.json"
    assert main([str(pdf), "--output", str(out)]) == 0
    payload = json.loads(out.read_text(encoding="utf-8"))
    assert payload["source"] == "capitulo.pdf"
