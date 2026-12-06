"""The generated PDF is well formed: its xref offsets point at its objects (pypdfium2 is not in CI)."""

import re

from hif_docparse.samples import text_pdf


def test_xref_offsets_point_at_objects() -> None:
    pdf = text_pdf([["Resolución Exenta N° 1"], ["Página dos", "(con paréntesis) y \\"]])
    start = int(re.findall(rb"startxref\n(\d+)", pdf)[-1])
    assert pdf[start:].startswith(b"xref")
    offsets = re.findall(rb"(\d{10}) 00000 n ", pdf)
    for number, offset in enumerate(offsets, start=1):
        assert pdf[int(offset) :].startswith(f"{number} 0 obj".encode())
    assert b"/Count 2" in pdf
    assert "Resolución".encode("cp1252") in pdf
    assert rb"\(con par" in pdf
