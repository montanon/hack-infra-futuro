"""The e-SEIA project export: a KMZ turned into points that carry no personal data."""

import io
import json
import zipfile
from pathlib import Path

import pytest

from scripts.geodata.http import Fetcher
from scripts.geodata.seia import SEIA, download_projects, kmz_to_geojson
from tests.geodata.fakeweb import FakeWeb

# The shape e-SEIA exports (checked 2026-12-05): ISO-8859-1, an empty <name>, the project name
# in the description's <b>, and the expediente id in the popup iframe's URL. The ExtendedData
# stands in for any field a future export might add, such as the titular.
KML = """<?xml version="1.0" encoding="ISO-8859-1"?>
<kml xmlns="http://www.opengis.net/kml/2.2"><Document><name>Proyectos</name>
<Placemark>
  <name></name>
  <description>
  <b>Instalación Fibra Óptica (Chapiquiña)</b>
  <![CDATA[ <iframe src="https://seia.sea.gob.cl/mapa/info.php?id=10&name=0"></iframe> ]]>
  </description>
  <ExtendedData><Data name="titular"><value>Juan Pérez, juan@example.org</value></Data></ExtendedData>
  <styleUrl>#diaApDot</styleUrl>
  <Point><coordinates>-69.53766700,-18.34326700</coordinates></Point>
</Placemark>
<Placemark>
  <name><![CDATA[Parque Eólico Sur]]></name>
  <description><![CDATA[ <iframe src="https://seia.sea.gob.cl/mapa/info.php?id=2147&name=0"></iframe> ]]></description>
  <styleUrl>#eiaReDot</styleUrl>
  <Point><coordinates>-72.1,-41.2,0</coordinates></Point>
</Placemark>
<Placemark><name>Sin coordenadas</name></Placemark>
</Document></kml>"""


def kmz(kml: str = KML) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("proyectos.kml", kml.encode("iso-8859-1"))
    return buf.getvalue()


def test_each_project_keeps_only_id_name_style_and_point() -> None:
    fc = kmz_to_geojson(kmz())
    assert fc["features"] == [
        {
            "type": "Feature",
            "geometry": {"type": "Point", "coordinates": [-69.537667, -18.343267]},
            "properties": {
                "id_expediente": 10,
                "nombre": "Instalación Fibra Óptica (Chapiquiña)",
                "estilo": "diaApDot",
            },
        },
        {
            "type": "Feature",
            "geometry": {"type": "Point", "coordinates": [-72.1, -41.2]},
            "properties": {"id_expediente": 2147, "nombre": "Parque Eólico Sur", "estilo": "eiaReDot"},
        },
    ]


def test_no_other_text_from_the_export_reaches_the_layer() -> None:
    text = json.dumps(kmz_to_geojson(kmz()), ensure_ascii=False)
    assert "Juan" not in text
    assert "@" not in text
    assert "iframe" not in text


def test_download_runs_the_search_first_then_writes_the_layer(tmp_path: Path) -> None:
    padded = kmz(KML.replace("</Document>", "<!--" + "x" * 20_000 + "--></Document>"))
    web = (
        FakeWeb()
        .on(f"{SEIA}/busqueda/buscarProyectoResumen.php", body=b"<html></html>")
        .on(f"{SEIA}/busqueda/buscarProyectoResumenAction.php", body=b"{}")
        .on(f"{SEIA}/mapa/generarKMZ.php", body=padded)
    )
    assert download_projects(Fetcher(web, tries=1, sleep=lambda _: None), SEIA, tmp_path) == 2
    assert [u.split("?")[0].rsplit("/", 1)[1] for u in web.urls()] == [
        "buscarProyectoResumen.php",
        "buscarProyectoResumenAction.php",
        "generarKMZ.php",
    ]
    layer = json.loads((tmp_path / "layers" / "sea" / "seia_proyectos.geojson").read_text())
    assert len(layer["features"]) == 2


def test_a_tiny_export_means_the_search_did_not_register(tmp_path: Path) -> None:
    web = FakeWeb().on(SEIA, body=b"PK")
    with pytest.raises(RuntimeError, match="search"):
        download_projects(Fetcher(web, tries=1, sleep=lambda _: None), SEIA, tmp_path)


def test_the_name_never_comes_from_outside_the_description() -> None:
    kml = KML.replace("<b>Instalación Fibra Óptica (Chapiquiña)</b>", "").replace(
        "<value>Juan Pérez, juan@example.org</value>", "<value><b>Juan Pérez</b></value>"
    )
    first = kmz_to_geojson(kmz(kml))["features"][0]
    assert first["properties"]["nombre"] is None


def test_a_single_quoted_encoding_declaration_is_honoured() -> None:
    fc = kmz_to_geojson(kmz(KML.replace('encoding="ISO-8859-1"', "encoding='ISO-8859-1'")))
    assert fc["features"][0]["properties"]["nombre"] == "Instalación Fibra Óptica (Chapiquiña)"


def test_an_unknown_encoding_is_a_value_error() -> None:
    with pytest.raises(ValueError, match="encoding"):
        kmz_to_geojson(kmz(KML.replace("ISO-8859-1", "FOO-1")))


def test_a_kmz_without_a_kml_is_a_runtime_error() -> None:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("readme.txt", "nothing here")
    with pytest.raises(RuntimeError, match=r"no \.kml"):
        kmz_to_geojson(buf.getvalue())


def test_an_export_with_no_projects_is_not_written(tmp_path: Path) -> None:
    empty = kmz('<?xml version="1.0"?><kml><Document><!--' + "x" * 20_000 + "--></Document></kml>")
    web = FakeWeb().on(SEIA, body=empty)
    with pytest.raises(RuntimeError, match="no projects"):
        download_projects(Fetcher(web, tries=1, sleep=lambda _: None), SEIA, tmp_path)
    assert not (tmp_path / "layers").exists()
