"""Detect a document's type from its first bytes, never from its name (e-SEIA links often have no extension)."""

import io
import zipfile
from dataclasses import dataclass
from pathlib import Path

HEAD_BYTES = 4096


class UnsupportedError(ValueError):
    """The bytes are not a format the service parses (archives, XML acts, plain text, unknown)."""


@dataclass(frozen=True)
class Kind:
    media_type: str
    suffix: str  # the engine picks its backend from the file suffix


PDF = Kind("application/pdf", ".pdf")
PNG = Kind("image/png", ".png")
JPEG = Kind("image/jpeg", ".jpg")
TIFF = Kind("image/tiff", ".tiff")
WEBP = Kind("image/webp", ".webp")
HTML = Kind("text/html", ".html")
DOCX = Kind("application/vnd.openxmlformats-officedocument.wordprocessingml.document", ".docx")
XLSX = Kind("application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", ".xlsx")
PPTX = Kind("application/vnd.openxmlformats-officedocument.presentationml.presentation", ".pptx")

_OOXML_MARKERS = (("word/document.xml", DOCX), ("xl/workbook.xml", XLSX), ("ppt/presentation.xml", PPTX))
_HTML_STARTS = (b"<!doctype html", b"<html")


_MAGIC: tuple[tuple[bytes, Kind], ...] = (
    (b"\x89PNG\r\n\x1a\n", PNG),
    (b"\xff\xd8\xff", JPEG),
    (b"II*\x00", TIFF),
    (b"MM\x00*", TIFF),
)


def sniff(data: bytes) -> Kind:
    """The kind of ``data``: the whole file for Office documents (a zip's directory is at its end), else its head."""
    head = data[:HEAD_BYTES]
    if head.removeprefix(b"\xef\xbb\xbf").lstrip().lower().startswith(_HTML_STARTS):
        return HTML  # before the PDF marker: a page that mentions "%PDF-" is still a page
    if b"%PDF-" in head[:1024]:  # some scanners write junk before the header; readers accept it
        return PDF
    if head.startswith(b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1"):
        raise UnsupportedError("legacy Office (.doc, .xls, .ppt) or a password-protected Office file")
    for magic, kind in _MAGIC:
        if head.startswith(magic):
            return kind
    if head.startswith(b"RIFF") and head[8:12] == b"WEBP":
        return WEBP
    if head.startswith(b"PK\x03\x04"):
        return _ooxml(data)
    raise UnsupportedError("unsupported format")


def _ooxml(data: bytes) -> Kind:
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as archive:  # reads the directory only, never a member
            names = set(archive.namelist())
    except zipfile.BadZipFile as exc:
        raise UnsupportedError("unreadable zip") from exc
    return _ooxml_kind(names)


def _ooxml_kind(names: set[str]) -> Kind:
    for marker, kind in _OOXML_MARKERS:
        if marker in names:
            return kind
    raise UnsupportedError("zip archive that is not an Office document")


def sniff_file(path: Path) -> Kind:
    """``sniff`` on a stored file, reading only its head unless it is a zip."""
    with path.open("rb") as handle:
        head = handle.read(HEAD_BYTES)
    if head.startswith(b"PK\x03\x04"):
        return _ooxml_file(path)
    return sniff(head)


def _ooxml_file(path: Path) -> Kind:
    try:
        with zipfile.ZipFile(path) as archive:
            names = set(archive.namelist())
    except zipfile.BadZipFile as exc:
        raise UnsupportedError("unreadable zip") from exc
    return _ooxml_kind(names)
