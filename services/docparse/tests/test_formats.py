"""Signed e-SEIA acts, KML and KMZ turned into HTML (HIF-152). Synthetic documents only: the RUT and the name are
invented, and the test checks they never reach the output."""

import io
import zipfile
from pathlib import Path

import pytest

from hif_docparse import formats, sniff
from hif_docparse.engine import UnparseableError

FAKE_RUT = "11111111-1"
FAKE_SIGNER = "Persona Ficticia Ejemplo"


def act(content: str = "<p>Se notifica el ICSARA del proyecto.</p>", *, documento: bool = True) -> bytes:
    """An act shaped like e-SEIA's: ISO-8859-1, a stylesheet line, the envelope, the act in a CDATA block."""
    body = f'<Documento ID="dia" tipo="xml"><![CDATA[{content}]]></Documento>' if documento else ""
    xml = (
        '<?xml version="1.0" encoding="ISO-8859-1"?>'
        '<?xml-stylesheet type="text/xml" href="http://example.invalid/generaXsl.php?id=1"?>\n'
        '<Document xmlns="http://www.e-seia.cl/seia/" Domain="Conama" Type="DIA">'
        f'<Signers><Signer><PI Type="Rut">{FAKE_RUT}</PI></Signer></Signers>'
        f'<Issuer><PI Type="Rut">{FAKE_RUT}</PI></Issuer>'
        f'<Attributes><Attribute Type="NOMBREFIRMANTE">{FAKE_SIGNER}</Attribute></Attributes>'
        f"<Date>201908291827</Date><Content>{body}</Content>"
        '<Signature xmlns="http://www.w3.org/2000/09/xmldsig#"><SignatureValue>AAAA</SignatureValue></Signature>'
        "</Document>"
    )
    return xml.encode("iso-8859-1")


KML = b"""<?xml version="1.0" encoding="UTF-8"?>
<kml xmlns="http://www.opengis.net/kml/2.2"><Document><name>Area del proyecto</name>
<Folder><name>Pozos</name>
<Placemark><name>Pozo 1</name><description><![CDATA[<table><tr><td>Caudal</td><td>12 l/s</td></tr></table>]]>
</description><ExtendedData><SchemaData schemaUrl="#s"><SimpleData name="ESTE">340157</SimpleData></SchemaData>
<Data name="uso"><value>riego</value></Data></ExtendedData>
<Point><coordinates>-70.1,-33.4,0</coordinates></Point></Placemark>
</Folder></Document></kml>"""


def kmz(kml: bytes = KML, name: str = "doc.kml") -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        archive.writestr(name, kml)
        archive.writestr("files/icon.png", b"\x89PNG\r\n\x1a\n")
    return buffer.getvalue()


def test_an_act_keeps_the_act_and_drops_the_envelope() -> None:
    out = formats.act_html(act("<p>Notificación del Informe consolidado (ICSARA).</p>"))
    assert "Notificación del Informe consolidado (ICSARA)." in out
    assert FAKE_RUT not in out
    assert FAKE_SIGNER not in out
    assert "SignatureValue" not in out
    assert "AAAA" not in out


def test_an_act_without_content_or_a_malformed_one_is_unparseable() -> None:
    with pytest.raises(UnparseableError, match="no content"):
        formats.act_html(act(documento=False))
    with pytest.raises(UnparseableError, match="malformed"):
        formats.act_html(act()[:-20])


def test_xml_with_a_dtd_or_entities_is_refused() -> None:
    bomb = (
        b'<?xml version="1.0"?><!DOCTYPE d [<!ENTITY a "aaaaaaaaaa"><!ENTITY b "&a;&a;&a;&a;&a;&a;&a;&a;">]>'
        b'<Document xmlns="http://www.e-seia.cl/seia/"><Content><Documento>&b;</Documento></Content></Document>'
    )
    with pytest.raises(UnparseableError):
        formats.act_html(bomb)


def test_kml_keeps_names_descriptions_and_data_in_order_without_coordinates() -> None:
    out = formats.kml_html(KML)
    order = [
        out.index(text) for text in ("Area del proyecto", "Pozos", "Pozo 1", "12 l/s", "ESTE: 340157", "uso: riego")
    ]
    assert order == sorted(order)
    assert "-70.1" not in out
    assert out.index("<h1>Area del proyecto") < out.index("<h2>Pozos") < out.index("<h3>Pozo 1")


def test_a_kmz_reads_its_main_kml(tmp_path: Path) -> None:
    path = tmp_path / "a.kmz"
    path.write_bytes(kmz())
    html_path = formats.as_html(path)
    assert html_path.suffix == ".html"
    assert "Pozo 1" in html_path.read_text(encoding="utf-8")


def test_a_kml_with_nothing_to_read_is_unparseable() -> None:
    with pytest.raises(UnparseableError):
        formats.kml_html(b'<kml xmlns="http://www.opengis.net/kml/2.2"><Document/></kml>')


def test_sniffing_acts_kml_kmz_and_other_xml(tmp_path: Path) -> None:
    assert sniff.sniff(act()) == sniff.ACT
    assert sniff.sniff(KML) == sniff.KML
    path = tmp_path / "x"
    path.write_bytes(kmz())
    assert sniff.sniff_file(path) == sniff.KMZ
    stylesheet = b'<?xml version="1.0"?><xsl:stylesheet xmlns:xsl="http://www.w3.org/1999/XSL/Transform"/>'
    with pytest.raises(sniff.UnsupportedError, match="neither"):
        sniff.sniff(stylesheet)
    path.write_bytes(kmz(name="readme.txt"))
    with pytest.raises(sniff.UnsupportedError):
        sniff.sniff_file(path)


def test_a_structured_oficio_is_read_section_by_section() -> None:
    """Some acts carry the act as elements, not as HTML: header, body with the observations, signer."""
    xml = (
        '<?xml version="1.0" encoding="ISO-8859-1"?>'
        '<Document xmlns="http://www.e-seia.cl/seia/"><Signers><Signer><PI Type="Rut">'
        f'{FAKE_RUT}</PI></Signer></Signers><Content><Documento ID="o" tipo="xml">'
        "<Encabezado><Numero>123</Numero><Materia>Solicita pronunciamiento</Materia></Encabezado>"
        "<Cuerpo><ParrafoTitular>En el marco de la evaluación</ParrafoTitular>"
        "<ObservacionesPorInterfaz><Interfaz><Texto><![CDATA[<p>Aclarar el caudal.</p>]]></Texto></Interfaz>"
        "</ObservacionesPorInterfaz></Cuerpo></Documento></Content></Document>"
    ).encode("iso-8859-1")
    out = formats.act_html(xml)
    order = [out.index(t) for t in ("Encabezado", "Numero: 123", "Materia: Solicita", "Cuerpo", "Aclarar el caudal.")]
    assert order == sorted(order)
    assert "Parrafo Titular: En el marco de la evaluación" in out
    assert "<p>Aclarar el caudal.</p>" in out
    assert FAKE_RUT not in out


def test_kml_with_an_undeclared_prefix_is_read() -> None:
    """Google Earth exports use ``xsi:`` without declaring it."""
    kml = b'<kml xmlns="http://www.opengis.net/kml/2.2" xsi:schemaLocation="x y"><Document><name>Trazado</name></Document></kml>'
    assert "Trazado" in formats.kml_html(kml)


def test_the_root_element_decides_not_a_mention_in_the_head() -> None:
    assert (
        sniff.sniff(b'<?xml version="1.0"?>\n<!-- exported -->\n<kml xmlns="http://www.opengis.net/kml/2.2"/>')
        == sniff.KML
    )
    assert sniff.sniff(b"<?xml version='1.0'?><Document xmlns='http://www.e-seia.cl/seia/'/>") == sniff.ACT
    with pytest.raises(sniff.UnsupportedError):
        sniff.sniff(b'<?xml version="1.0"?><gpx><!-- <kml> --></gpx>')
    with pytest.raises(sniff.UnsupportedError):
        sniff.sniff(b'<?xml version="1.0"?><Document xmlns="http://example.org/other"/>')


@pytest.mark.parametrize(
    "case",
    ["deep-act", "deep-kml", "encoding"],
)
def test_a_broken_document_is_unparseable_never_a_crash(tmp_path: Path, case: str) -> None:
    nested = "<a>" * 3000 + "x" + "</a>" * 3000
    data = {
        "deep-act": act(documento=False).replace(
            b"<Content></Content>", f"<Content><Documento>{nested}</Documento></Content>".encode()
        ),
        "deep-kml": f'<kml xmlns="http://www.opengis.net/kml/2.2">{"<Folder>" * 3000}{"</Folder>" * 3000}</kml>'.encode(),
        "encoding": b'<?xml version="1.0" encoding="foo"?><kml/>',
    }[case]
    path = tmp_path / ("a.xml" if case == "deep-act" else "a.kml")
    path.write_bytes(data)
    with pytest.raises(UnparseableError):
        formats.as_html(path)


def test_a_kmz_with_a_corrupt_stream_is_unparseable(tmp_path: Path) -> None:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("doc.kml", KML * 50)
    data = bytearray(buffer.getvalue())
    data[60:80] = b"\x00" * 20  # inside the deflate stream; the directory at the end stays intact
    path = tmp_path / "a.kmz"
    path.write_bytes(bytes(data))
    assert sniff.sniff_file(path) == sniff.KMZ
    with pytest.raises(UnparseableError):
        formats.as_html(path)


def test_text_with_a_less_than_sign_keeps_its_words() -> None:
    kml = b'<kml xmlns="http://www.opengis.net/kml/2.2"><Document><name>A</name><description>caudal &lt;5 l/s y &gt; 2 m</description></Document></kml>'
    out = formats.kml_html(kml)
    assert "caudal &lt;5 l/s y &gt; 2 m" in out  # no tag in it: escaped, every word kept
