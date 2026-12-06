"""HIF-228: the pure index parser, on synthetic fixtures of the two e-SEIA table templates."""

from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from hif_seia_fetch.index import detect_challenge, parse_index

FIXTURES = Path(__file__).parent / "fixtures"
SANTIAGO = ZoneInfo("America/Santiago")


def _html(name: str) -> str:
    return (FIXTURES / name).read_text(encoding="utf-8")


def test_current_template_parses_every_row() -> None:
    rows = parse_index(_html("index_current.html"))

    assert [(r.row_no, r.folio, r.official_number, r.doc_type) for r in rows] == [
        (1, "2024-13-105-1", None, "Declaración de impacto ambiental (DIA)"),
        (2, "2024-13-105-2", "202413103279", "Resolución de Admisibilidad"),
        (3, "2024-13-105-3", None, "Carta de envío texto radiodifusión"),
    ]
    assert rows[0].generated_at == datetime(2024, 4, 11, 9, 15, 30, tzinfo=SANTIAGO)
    assert rows[2].generated_at is None
    assert rows[0].sender == "Titular Demo SpA"
    assert rows[2].recipient == "12 destinatarios"


def test_current_template_urls_are_absolute() -> None:
    rows = parse_index(_html("index_current.html"))

    assert [r.url for r in rows] == [
        "https://seia.sea.gob.cl/expediente/documentos/documento.php?idDocumento=2161802019",
        "https://firma.sea.gob.cl/publicaciones/2024/04/20/1713600000_2161802100",
        None,
    ]
    assert rows[0].seia_document_id == 2161802019
    assert rows[1].seia_document_id is None


def test_legacy_template_parses_seven_columns() -> None:
    rows = parse_index(_html("index_legacy.html"))

    assert [(r.row_no, r.folio, r.official_number, r.doc_type) for r in rows] == [
        (1, "2021-13-7-1", None, "Estudio de impacto ambiental"),
        (2, "2021-13-7-2", "0191/2021", "ICSARA"),
    ]
    assert rows[1].generated_at == datetime(2021, 5, 10, 12, 30, 45, tzinfo=SANTIAGO)
    assert rows[1].url == "https://seia.sea.gob.cl/archivos/2021/05/10/abc_1.pdf"
    assert rows[0].seia_document_id == 2150000001


def test_a_page_without_the_table_has_no_rows() -> None:
    assert parse_index("<html><body>nada</body></html>") == []


def test_the_challenge_page_is_detected_and_the_index_is_not() -> None:
    assert detect_challenge(_html("challenge.html"))
    assert not detect_challenge(_html("index_current.html"))


def test_a_date_without_time_is_read_as_local_midnight() -> None:
    # The live index (expediente 6274, 2026-12-06) prints "23/10/2013", with no time (HIF-230).
    html = _html("index_current.html").replace("11/04/2024 09:15:30", "23/10/2013")

    rows = parse_index(html)

    assert rows[0].generated_at == datetime(2013, 10, 23, tzinfo=SANTIAGO)
