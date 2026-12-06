from pathlib import Path

from scripts.map_dataset.kml import extract_names, parse_kml_text

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures"


def test_parse_kml_text_pairs_the_bold_description_with_the_iframe_id() -> None:
    text = """<Placemark>
      <name></name>
      <description><b>Planta Ejemplo</b><![CDATA[<iframe src="info.php?id=42&name=0"></iframe>]]></description>
    </Placemark>"""

    assert parse_kml_text(text) == {42: "Planta Ejemplo"}


def test_parse_kml_text_skips_a_placemark_without_a_recognisable_name_or_id() -> None:
    text = "<Placemark><name></name><description>no id here</description></Placemark>"

    assert parse_kml_text(text) == {}


def test_extract_names_decodes_the_kmz_as_iso_8859_1_keeping_accents() -> None:
    names = extract_names(FIXTURES / "sample_proyectos.kmz")

    assert names == {
        101: "Instalación Fibra Óptica de Prueba",
        102: "Planta Minera Doña Prueba",
    }
