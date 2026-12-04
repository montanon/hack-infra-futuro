"""The SEIA capture parses what the SEA actually sends, and never carries a proponent.

No test here touches the network: every payload is a fixture shaped like a recorded response
(see the module docstring of ``scripts/fetch_seia_projects`` for where the shapes come from).
"""

import io
import json
import zipfile
from pathlib import Path

import pytest

from scripts.fetch_seia_projects import (
    DROPPED_FIELDS,
    FetchError,
    page_offset,
    parse_points,
    parse_rows,
    to_project,
    write_dataset,
)

ROW: dict[str, object] = {
    "EXPEDIENTE_ID": "31",
    "EXPEDIENTE_NOMBRE": "Gasoducto Gas Andes",
    "REGION_NOMBRE": "Región Metropolitana de Santiago",
    "COMUNA_NOMBRE": "San Bernardo",
    "WORKFLOW_DESCRIPCION": "EIA",
    "ESTADO_PROYECTO": "Aprobado",
    "FECHA_PRESENTACION_FORMAT": "02/04/1993",
    "DESCRIPCION_TIPOLOGIA": "Oleoductos, gasoductos",
    "INVERSION_MM": "6.0E+7",
    "EXPEDIENTE_URL_FICHA": "https://seia.sea.gob.cl/expediente/expediente.php?id_expediente=31",
    "TITULAR": "Una Persona Natural",
    "ENCARGADO": "Otra Persona",
}

KML = """<?xml version="1.0" encoding="UTF-8"?>
<kml><Document>
  <Placemark>
    <description><b>Gasoducto Gas Andes</b>
      <iframe src="https://seia.sea.gob.cl/mapa/info.php?id=31&amp;name=0"></iframe>
    </description>
    <Point><coordinates>-70.72181100,-33.56218900</coordinates></Point>
  </Placemark>
  <Placemark>
    <description><b>Sin punto</b>
      <iframe src="https://seia.sea.gob.cl/mapa/info.php?id=99&amp;name=0"></iframe>
    </description>
  </Placemark>
</Document></kml>"""


def _kmz(kml: str = KML, name: str = "proyectos.kml") -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        archive.writestr(name, kml)
    return buffer.getvalue()


def test_offset_counts_tens_of_rows_not_pages() -> None:
    # The endpoint builds it as (start / 10) + 1 whatever the page size; advancing by one
    # would re-read 90 of every 100 rows.
    assert page_offset(1, limit=100) == 1
    assert page_offset(2, limit=100) == 11
    assert page_offset(3, limit=100) == 21
    assert page_offset(2, limit=10) == 2


def test_rows_are_read_as_latin1_because_that_is_what_the_header_says() -> None:
    payload = json.dumps({"status": True, "data": [ROW], "recordsTotal": 5239}, ensure_ascii=False)
    rows, total = parse_rows(payload.encode("latin-1"))
    assert total == 5239
    assert rows[0]["REGION_NOMBRE"] == "Región Metropolitana de Santiago"


def test_a_refusal_from_the_endpoint_is_an_error_not_an_empty_result() -> None:
    with pytest.raises(FetchError):
        parse_rows(json.dumps({"status": False}).encode())
    with pytest.raises(FetchError):
        parse_rows(b"<html>503</html>")


def test_points_come_back_keyed_by_expediente_id() -> None:
    points = parse_points(_kmz())
    assert points == {"31": (-70.721811, -33.562189)}


def test_a_placemark_without_a_point_is_skipped_rather_than_guessed() -> None:
    assert "99" not in parse_points(_kmz())


def test_a_kmz_that_is_not_a_kmz_says_so() -> None:
    with pytest.raises(FetchError):
        parse_points(b"not a zip")
    with pytest.raises(FetchError):
        parse_points(_kmz(name="readme.txt"))


def test_a_project_carries_no_proponent() -> None:
    project = to_project(ROW, (-70.72, -33.56))
    # This repository is public (AGENTS.md §7): the proponent can be a natural person.
    serialised = json.dumps(project, ensure_ascii=False)
    for dropped in DROPPED_FIELDS:
        assert str(ROW[dropped]) not in serialised
    assert project["id"] == "31"
    assert project["status"] == "Aprobado"
    assert project["instrument"] == "EIA"
    assert project["position"] == [-70.72, -33.56]


def test_an_unreadable_investment_is_absent_rather_than_zero() -> None:
    assert to_project({**ROW, "INVERSION_MM": ""}, (0.0, 0.0))["investmentMMUSD"] is None
    assert to_project(ROW, (0.0, 0.0))["investmentMMUSD"] == 6e7


def test_the_manifest_states_the_source_and_that_there_is_no_personal_data(tmp_path: Path) -> None:
    write_dataset([to_project(ROW, (-70.72, -33.56))], ["13"], out_dir=tmp_path)
    manifest = json.loads((tmp_path / "seia-projects.manifest.json").read_text(encoding="utf-8"))
    assert manifest["count"] == 1
    assert manifest["regions"] == ["13"]
    assert "personalData" in manifest
    assert "Servicio de Evaluación Ambiental" in manifest["source"]
    assert manifest["captured"]
    dataset = json.loads((tmp_path / "seia-projects.json").read_text(encoding="utf-8"))
    # Columnar: repeated strings live in tables, a project is a positional row.
    assert dataset["columns"] == manifest["columns"]
    assert dataset["comunas"] == ["San Bernardo"]
    row = dataset["projects"][0]
    assert row[dataset["columns"].index("name")] == "Gasoducto Gas Andes"
    assert row[dataset["columns"].index("comuna")] == 0
    assert row[dataset["columns"].index("year")] == 1993
    assert row[dataset["columns"].index("isEIA")] == 1
