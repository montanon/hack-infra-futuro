"""The content type of a file, read from its bytes, never from its name or a client's claim (design §5.6b).

The vocabulary is ``BLOB_CONTENT_TYPES`` (the ``blob.content_type`` CHECK). ZIP containers that are documents
(OOXML, ODF, KMZ) get their own family, so they are never expanded as archives.
"""

import zipfile
from pathlib import Path

PDF = "application/pdf"
ZIP = "application/zip"
RAR = "application/vnd.rar"
XML = "application/xml"
HTML = "text/html"
PLAIN = "text/plain"
TSV = "text/tab-separated-values"
PNG = "image/png"
JPEG = "image/jpeg"
TIFF = "image/tiff"
OOXML = "application/vnd.openxmlformats-officedocument"
ODF = "application/vnd.oasis.opendocument"
KMZ = "application/vnd.google-earth.kmz"
OCTET = "application/octet-stream"

_HEAD = 1024
_FIRST_PRINTABLE = 0x20  # space; below it only tab, CR and LF appear in text


def sniff(path: Path) -> str:
    with path.open("rb") as f:
        head = f.read(_HEAD)
    if head.startswith(b"PK\x03\x04"):
        return _zip_family(path)
    for magic, kind in (
        (b"%PDF-", PDF),
        (b"Rar!\x1a\x07", RAR),
        (b"\x89PNG\r\n\x1a\n", PNG),
        (b"\xff\xd8\xff", JPEG),
        (b"II*\x00", TIFF),
        (b"MM\x00*", TIFF),
    ):
        if head.startswith(magic):
            return kind
    text = head.removeprefix(b"\xef\xbb\xbf").lstrip().lower()
    if text.startswith(b"<?xml"):
        return HTML if b"<html" in text else XML
    if text.startswith((b"<!doctype html", b"<html")):
        return HTML
    if _is_text(head):
        return TSV if path.suffix.lower() == ".tsv" else PLAIN
    return OCTET


def _zip_family(path: Path) -> str:
    try:
        with zipfile.ZipFile(path) as z:
            root = {name for name in z.namelist() if "/" not in name.rstrip("/")}
    except zipfile.BadZipFile:
        return OCTET
    if "[Content_Types].xml" in root:
        return OOXML
    if "mimetype" in root:
        return ODF
    if "doc.kml" in root:
        return KMZ
    return ZIP


def _is_text(head: bytes) -> bool:
    if b"\x00" in head:
        return False
    try:
        head.decode("utf-8")
    except UnicodeDecodeError:  # e-SEIA text is often ISO-8859-1: accept it unless it holds control bytes
        return all(b >= _FIRST_PRINTABLE or b in b"\t\r\n" for b in head)
    return True
