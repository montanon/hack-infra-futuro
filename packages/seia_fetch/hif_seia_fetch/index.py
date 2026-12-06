"""Parse an e-SEIA evaluation index (``xhr_expediente2.php``): pure functions, no network.

Two templates (corpus ``seia/expediente-anatomy.md``): the current ``<table id='tbldocumentos'>`` with
8 columns (the last one Acciones) and the 2021-2022 ``<table class='tabla_datos_linea'>`` with 7. The
first seven columns are in the same order in both: Nº, numero oficial, folio, document type (a link),
sender, recipient, generated at.
"""

import re
from dataclasses import dataclass
from datetime import datetime
from html.parser import HTMLParser
from typing import Final
from urllib.parse import urljoin
from zoneinfo import ZoneInfo

BASE_URL: Final = "https://seia.sea.gob.cl/expediente/"
LOCAL_TIME: Final = ZoneInfo("America/Santiago")
CHALLENGE_MARKER: Final = "eval(function(p,a,c,k,e,d)"
_TABLE_IDS: Final = ("tbldocumentos", "tabla_datos_linea")
_MIN_COLUMNS: Final = 7
_ID_DOCUMENTO = re.compile(r"idDocumento=(\d+)")


@dataclass(frozen=True)
class IndexRow:
    row_no: int
    official_number: str | None  # resolution or oficio number; empty for letters
    folio: str | None  # 2024-13-105-40
    doc_type: str  # the exact e-SEIA label
    sender: str | None
    recipient: str | None
    generated_at: datetime | None
    url: str | None  # absolute; the link of the document-type cell

    @property
    def seia_document_id(self) -> int | None:
        match = _ID_DOCUMENTO.search(self.url or "")
        return int(match.group(1)) if match else None


def detect_challenge(html: str) -> bool:
    """True when the page is the anti-bot challenge instead of the index."""
    return CHALLENGE_MARKER in html


class _Table(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.rows: list[list[tuple[str, str | None]]] = []  # cells: (text, first href)
        self._in_table = False
        self._row: list[tuple[str, str | None]] | None = None
        self._cell: list[str] | None = None
        self._href: str | None = None

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        a = dict(attrs)
        if tag == "table" and (a.get("id") in _TABLE_IDS or a.get("class") in _TABLE_IDS):
            self._in_table = True
        elif not self._in_table:
            return
        elif tag == "tr":
            self._row = []
        elif tag in ("td", "th") and self._row is not None:
            self._cell, self._href = [], None
        elif tag == "a" and self._cell is not None and self._href is None:
            self._href = a.get("href")

    def handle_endtag(self, tag: str) -> None:
        if not self._in_table:
            return
        if tag in ("td", "th") and self._cell is not None and self._row is not None:
            self._row.append((" ".join("".join(self._cell).split()), self._href))
            self._cell = None
        elif tag == "tr" and self._row is not None:
            self.rows.append(self._row)
            self._row = None
        elif tag == "table":
            self._in_table = False

    def handle_data(self, data: str) -> None:
        if self._cell is not None:
            self._cell.append(data)


# The live index prints either a full timestamp or only the day (HIF-230).
_TIME_FORMATS = ("%d/%m/%Y %H:%M:%S", "%d/%m/%Y %H:%M", "%d/%m/%Y")


def _time(value: str) -> datetime | None:
    for fmt in _TIME_FORMATS:
        try:
            return datetime.strptime(value, fmt).replace(tzinfo=LOCAL_TIME)
        except ValueError:
            continue
    return None


def parse_index(html: str) -> list[IndexRow]:
    """The document rows of the index, in e-SEIA's order; header rows are skipped."""
    parser = _Table()
    parser.feed(html)
    rows: list[IndexRow] = []
    for cells in parser.rows:
        if len(cells) < _MIN_COLUMNS or not cells[0][0].isdigit():
            continue
        number, official, folio, doc_type, sender, recipient, when = cells[:_MIN_COLUMNS]
        href = doc_type[1]
        rows.append(
            IndexRow(
                row_no=int(number[0]),
                official_number=official[0] or None,
                folio=folio[0] or None,
                doc_type=doc_type[0],
                sender=sender[0] or None,
                recipient=recipient[0] or None,
                generated_at=_time(when[0]),
                url=urljoin(BASE_URL, href) if href else None,
            )
        )
    return rows
