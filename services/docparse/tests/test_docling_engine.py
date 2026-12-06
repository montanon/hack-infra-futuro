"""The real engine on generated Spanish documents: a text layer, and a scanned page that needs Tesseract.

Needs the ``engine`` extra, Tesseract with ``spa`` and the models (``DOCPARSE_ARTIFACTS_PATH``); skipped otherwise.
Asserts words, not bytes: the text can differ across machines (see ``ParseResult``).
"""

import importlib.util
import os
import shutil
from pathlib import Path

import pytest

from hif_docparse.engine import PageRangeError, ParseOptions, UnparseableError
from hif_docparse.samples import text_pdf
from hif_docparse.settings import Settings

pytestmark = [
    pytest.mark.docling,
    pytest.mark.skipif(importlib.util.find_spec("docling") is None, reason="the engine extra is not installed"),
    pytest.mark.skipif(shutil.which("tesseract") is None, reason="Tesseract is not installed"),
    pytest.mark.skipif(not os.environ.get("DOCPARSE_ARTIFACTS_PATH"), reason="DOCPARSE_ARTIFACTS_PATH is not set"),
]


@pytest.fixture(scope="module")
def engine():  # type: ignore[no-untyped-def]  # the engine type lives behind the optional import
    from hif_docparse.docling_engine import DoclingEngine

    built = DoclingEngine(Settings(table_structure=False, num_threads=2))
    built.warm()
    return built


def scanned_pdf(path: Path, lines: list[str], *, rotate: int = 0) -> Path:
    from PIL import Image, ImageDraw, ImageFont

    image = Image.new("L", (1700, 2200), color=255)
    draw = ImageDraw.Draw(image)
    font = ImageFont.load_default(size=40)
    for i, line in enumerate(lines):
        draw.text((120, 200 + i * 70), line, fill=0, font=font)
    image.rotate(rotate, expand=True, fillcolor=255).save(path, "PDF", resolution=200.0)
    return path


BODY = [  # short enough to fit the canvas; PIL's default font has no accented glyphs, so the asserts avoid them
    "Que, con fecha 12 de marzo de 2020, el titular presentó la Declaración de Impacto",
    "Ambiental del proyecto ante el Servicio de Evaluación Ambiental de la Región.",
    "Que, durante el proceso de evaluación, los órganos de la administración del Estado",
    "con competencia ambiental emitieron sus pronunciamientos, que constan en el expediente.",
] * 4


def test_text_layer_by_page(engine, tmp_path: Path) -> None:  # type: ignore[no-untyped-def]
    path = tmp_path / "doc.pdf"
    path.write_bytes(text_pdf([["Resolución Exenta N° 12"], ["Declaración de Impacto Ambiental"]]))
    out = engine.parse(path, ParseOptions(max_pages=10, include_document=True))
    assert out["status"] == "success"
    assert [p["page_no"] for p in out["pages"]] == [1, 2]
    assert "Resolución Exenta" in out["pages"][0]["text"]
    assert [p["ocr"] for p in out["pages"]] == [False, False]
    assert out["pages"][0]["ocr_confidence"] is None
    assert "Impacto Ambiental" in out["pages"][1]["text"]
    assert out["document"]["schema_name"] == "DoclingDocument"


def test_scanned_page_is_read_with_ocr(engine, tmp_path: Path) -> None:  # type: ignore[no-untyped-def]
    path = scanned_pdf(tmp_path / "scan.pdf", ["SERVICIO DE EVALUACION AMBIENTAL", "Informe consolidado"])
    out = engine.parse(path, ParseOptions(max_pages=10, include_document=False))
    assert out["pages"][0]["ocr"] is True
    assert 0.5 < out["pages"][0]["ocr_confidence"] <= 1.0
    text = out["pages"][0]["text"].upper()
    assert "EVALUACION" in text
    assert "INFORME" in text


def test_a_sideways_scan_is_turned_upright(engine, tmp_path: Path) -> None:  # type: ignore[no-untyped-def]
    path = scanned_pdf(tmp_path / "sideways.pdf", BODY, rotate=90)
    text = engine.parse(path, ParseOptions(max_pages=10, include_document=False))["pages"][0]["text"]
    assert "pronunciamientos" in text
    assert "competencia ambiental" in text


def test_max_pages_truncates(engine, tmp_path: Path) -> None:  # type: ignore[no-untyped-def]
    path = tmp_path / "long.pdf"
    path.write_bytes(text_pdf([[f"Página {n}"] for n in range(1, 6)]))
    out = engine.parse(path, ParseOptions(max_pages=2, include_document=False))
    assert (out["page_count"], out["truncated"], len(out["pages"])) == (5, True, 2)


def test_a_window_of_pages(engine, tmp_path: Path) -> None:  # type: ignore[no-untyped-def]
    path = tmp_path / "long.pdf"
    path.write_bytes(text_pdf([[f"Página {n}"] for n in range(1, 6)]))
    out = engine.parse(path, ParseOptions(first_page=3, max_pages=2))
    assert [p["page_no"] for p in out["pages"]] == [3, 4]
    assert "Página 3" in out["pages"][0]["text"]
    assert (out["page_count"], out["truncated"]) == (5, True)
    last = engine.parse(path, ParseOptions(first_page=4, max_pages=10))
    assert ([p["page_no"] for p in last["pages"]], last["truncated"]) == ([4, 5], False)
    with pytest.raises(PageRangeError):
        engine.parse(path, ParseOptions(first_page=6))


def test_html_is_one_page(engine, tmp_path: Path) -> None:  # type: ignore[no-untyped-def]
    path = tmp_path / "acto.html"
    path.write_text("<html><body><h1>Resolución</h1><p>Se califica favorablemente.</p></body></html>", "utf-8")
    out = engine.parse(path, ParseOptions(max_pages=10, include_document=False))
    assert (out["paginated"], len(out["pages"])) == (False, 1)
    assert "califica favorablemente" in out["pages"][0]["text"]


def test_damaged_pdf_is_unparseable(engine, tmp_path: Path) -> None:  # type: ignore[no-untyped-def]
    path = tmp_path / "broken.pdf"
    path.write_bytes(b"%PDF-1.4\n garbage without objects")
    with pytest.raises(UnparseableError):
        engine.parse(path, ParseOptions(max_pages=10, include_document=False))


def test_a_paragraph_across_a_page_break_is_split_by_page(engine, tmp_path: Path) -> None:  # type: ignore[no-untyped-def]
    """docling merges a paragraph that continues on the next page into one item on its first page; each page
    must still carry its own words, or a citation to page 2 points at text stored under page 1."""
    path = tmp_path / "para.pdf"
    path.write_bytes(
        text_pdf(
            [
                ["El titular presenta la DIA", "del proyecto en la comuna"],
                ["de Antofagasta, region de", "Antofagasta, y declara"],
                ["que cumple la normativa."],
            ]
        )
    )
    pages = engine.parse(path, ParseOptions())["pages"]
    assert [p["text"] for p in pages] == [
        "El titular presenta la DIA del proyecto en la comuna",
        "de Antofagasta, region de Antofagasta, y declara",
        "que cumple la normativa.",
    ]
    assert "de Antofagasta" in pages[1]["markdown"]
    assert "Antofagasta" not in pages[0]["markdown"]


def test_the_fingerprint_carries_docparse_output_revision(engine) -> None:  # type: ignore[no-untyped-def]
    """A change in docparse's own output must change the identity of a parse, not only docling's versions."""
    assert engine.fingerprint()["docparse_output"] == "4"


def test_a_signed_act_is_one_page_without_its_signer(engine, tmp_path: Path) -> None:  # type: ignore[no-untyped-def]
    from tests.test_formats import FAKE_RUT, FAKE_SIGNER, act

    path = tmp_path / "act.xml"
    path.write_bytes(act("<p><b>Santiago, 29 de agosto de 2019</b></p><p>Se notifica el ICSARA.</p>"))
    out = engine.parse(path, ParseOptions())
    assert [p["page_no"] for p in out["pages"]] == [1]
    assert out["paginated"] is False
    assert "Se notifica el ICSARA." in out["pages"][0]["text"]
    assert FAKE_RUT not in str(out)
    assert FAKE_SIGNER not in str(out)


def test_a_kmz_is_one_page_of_names_and_data(engine, tmp_path: Path) -> None:  # type: ignore[no-untyped-def]
    from tests.test_formats import kmz

    path = tmp_path / "a.kmz"
    path.write_bytes(kmz())
    text = engine.parse(path, ParseOptions())["pages"][0]["text"]
    assert "Pozo 1" in text
    assert "12 l/s" in text
    assert "-70.1" not in text
