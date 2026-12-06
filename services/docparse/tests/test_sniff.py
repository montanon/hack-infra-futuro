"""The file type comes from the bytes: e-SEIA links often have no extension and a name can name a person."""

import io
import zipfile

import pytest

from hif_docparse.samples import text_pdf
from hif_docparse.sniff import UnsupportedError, sniff


def ooxml(member: str) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("[Content_Types].xml", "<Types/>")
        z.writestr(member, "<x/>")
    return buf.getvalue()


@pytest.mark.parametrize(
    ("head", "media_type"),
    [
        (text_pdf([["Hola"]]), "application/pdf"),
        (b"\n\r %PDF-1.7\n...", "application/pdf"),  # junk before the header, as some scanners write
        (b"\x89PNG\r\n\x1a\n....", "image/png"),
        (b"\xff\xd8\xff\xe0....", "image/jpeg"),
        (b"II*\x00....", "image/tiff"),
        (b"MM\x00*....", "image/tiff"),
        (b"RIFF\x00\x00\x00\x00WEBPVP8 ", "image/webp"),
        (b"\xef\xbb\xbf  <!DOCTYPE html><html><body>Hola</body></html>", "text/html"),
        (b"<html lang='es'><head><meta charset='iso-8859-1'>", "text/html"),
        (b"<!DOCTYPE html><p>Descargue el archivo (%PDF-1.4)</p>", "text/html"),
        (ooxml("word/document.xml"), "application/vnd.openxmlformats-officedocument.wordprocessingml.document"),
        (ooxml("xl/workbook.xml"), "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"),
        (ooxml("ppt/presentation.xml"), "application/vnd.openxmlformats-officedocument.presentationml.presentation"),
    ],
)
def test_detects_supported_types(head: bytes, media_type: str) -> None:
    assert sniff(head).media_type == media_type


@pytest.mark.parametrize(
    "head",
    [
        b"",
        b"plain text, no markup",
        b"<?xml version='1.0' encoding='ISO-8859-1'?><Documento/>",  # XML that is not an e-SEIA act or KML
        b"Rar!\x1a\x07\x00",
        ooxml("shapes/layer.shp"),  # a zip that is neither Office nor KMZ (archives: /unpack, HIF-153)
        b"PK\x03\x04 truncated zip",
    ],
    ids=["empty", "text", "xml", "rar", "zip", "bad-zip"],
)
def test_rejects_everything_else(head: bytes) -> None:
    with pytest.raises(UnsupportedError):
        sniff(head)


def test_ole2_says_why() -> None:
    with pytest.raises(UnsupportedError, match="password-protected"):
        sniff(b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1" + b"\x00" * 100)


def test_each_type_has_a_file_suffix() -> None:
    assert sniff(text_pdf([["x"]])).suffix == ".pdf"
    assert sniff(ooxml("xl/workbook.xml")).suffix == ".xlsx"
