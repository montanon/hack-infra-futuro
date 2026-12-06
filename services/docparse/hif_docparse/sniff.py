"""Detect a document's type from its first bytes, never from its name (e-SEIA links often have no extension)."""

import io
import re
import zipfile
from dataclasses import dataclass
from pathlib import Path

HEAD_BYTES = 4096


class UnsupportedError(ValueError):
    """The bytes are not a format the service parses (archives, other XML, plain text, unknown)."""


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
ACT = Kind("application/xml", ".xml")  # a signed e-SEIA act; no other XML is accepted
KML = Kind("application/vnd.google-earth.kml+xml", ".kml")
KMZ = Kind("application/vnd.google-earth.kmz", ".kmz")

_OOXML_MARKERS = (("word/document.xml", DOCX), ("xl/workbook.xml", XLSX), ("ppt/presentation.xml", PPTX))
_HTML_STARTS = (b"<!doctype html", b"<html")
_SEIA_NS = re.compile(rb"\bxmlns\s*=\s*([\"\'])http://www\.e-seia\.cl/seia/\1")
_PROLOG = re.compile(rb"\s*(<\?.*?\?>|<!--.*?-->|<!DOCTYPE[^>]*>)", re.DOTALL)
_ROOT = re.compile(rb"\s*<([A-Za-z_][\w.-]*:)?([A-Za-z_][\w.-]*)\b([^>]*)>?")


_MAGIC: tuple[tuple[bytes, Kind], ...] = (
    (b"\x89PNG\r\n\x1a\n", PNG),
    (b"\xff\xd8\xff", JPEG),
    (b"II*\x00", TIFF),
    (b"MM\x00*", TIFF),
)


def sniff(data: bytes) -> Kind:
    """The kind of ``data``: the whole file for Office documents (a zip's directory is at its end), else its head."""
    head = data[:HEAD_BYTES]
    text = head.removeprefix(b"\xef\xbb\xbf").lstrip()
    if text.lower().startswith(_HTML_STARTS):
        return HTML  # before the PDF marker: a page that mentions "%PDF-" is still a page
    if text.startswith((b"<?xml", b"<kml", b"<!--")):
        return _xml(text)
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


def _xml(head: bytes) -> Kind:
    """The kind of an XML document from its root element, after the prolog and any comments."""
    position = 0
    while prolog := _PROLOG.match(head, position):
        position = prolog.end()
    root = _ROOT.match(head, position)
    name = root.group(2) if root else b""
    if name == b"Document" and root and _SEIA_NS.search(root.group(3)):
        return ACT
    if name == b"kml":
        return KML
    if name.lower() == b"html":
        return HTML
    raise UnsupportedError("XML that is neither a signed e-SEIA act nor KML")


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
    if any(name.lower().endswith(".kml") for name in names):
        return KMZ
    raise UnsupportedError("zip archive that is not an Office document or a KMZ")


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


ZIP = Kind("application/zip", ".zip")
RAR = Kind("application/vnd.rar", ".rar")
SEVEN_Z = Kind("application/x-7z-compressed", ".7z")
ARCHIVES = (ZIP, RAR, SEVEN_Z)


def archive_kind(path: Path) -> Kind | None:
    """The archive kind of a stored file, for ``/unpack``; None for anything else. A zip that is an Office
    document or a KMZ is a document, not an archive."""
    with path.open("rb") as handle:
        head = handle.read(8)
    if head.startswith(b"Rar!\x1a\x07"):
        return RAR
    if head.startswith(b"7z\xbc\xaf\x27\x1c"):
        return SEVEN_Z
    if head.startswith((b"PK\x03\x04", b"PK\x05\x06")):
        try:
            sniff_file(path)
        except UnsupportedError:
            return ZIP  # unreadable zips too: unpacking reports them as damaged
        return None
    return None
