"""The SEIA seed snapshot in data/seed/seia is complete, consistent and untouched (HIF-26, docs/data/seia-seed.md)."""

import csv
import json
from collections import Counter
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest

from scripts.seia_seed_manifest import MANIFEST, SEED_DIR, build_manifest, render

SENTINEL_ISO = "1900-01-01"
SENTINEL_MS = "-2208988800000"
EXPEDIENTE = "2147933035"
MAP_KEYS = {
    "id", "nombre", "via", "region", "comunas", "titular", "tipologia",
    "estado", "presentacion", "calificacion", "inversion_us", "url",
}  # fmt: skip


def _csv(name: str) -> list[dict[str, str]]:
    with (SEED_DIR / name).open(newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def _features(name: str) -> list[dict[str, Any]]:
    features: list[dict[str, Any]] = json.loads((SEED_DIR / name).read_text(encoding="utf-8"))["features"]
    return features


@pytest.fixture(scope="module")
def inventory() -> list[dict[str, str]]:
    return _csv("proyectos_seia.csv")


def test_manifest_matches_every_file() -> None:
    assert MANIFEST.read_text(encoding="utf-8") == render(build_manifest())


def test_inventory_has_one_row_per_expediente_split_by_via(inventory: list[dict[str, str]]) -> None:
    assert len(inventory) == 30002
    assert len({r["ID_EXPEDIENTE"] for r in inventory}) == 30002
    assert Counter(r["VIA_EVALUACION"] for r in inventory) == {"DIA": 28408, "EIA": 1594}


def test_inventory_status_distribution(inventory: list[dict[str, str]]) -> None:
    assert Counter(r["ESTADO_EVALUACION"] for r in inventory) == {
        "Aprobado": 18774,
        "Desistido": 4455,
        "No Admitido a Tramitación": 4380,
        "Rechazado": 1265,
        "No calificado": 681,
        "Caducado": 188,
        "En Calificación": 116,
        "Abandonado": 80,
        "Revocado": 39,
        "Renuncia RCA": 24,
    }


def test_unknown_qualification_date_is_the_1900_sentinel_in_both_encodings(inventory: list[dict[str, str]]) -> None:
    raw = {r["ID_EXPEDIENTE"] for r in inventory if r["FECHA_CALIFICACION"] == SENTINEL_MS}
    iso = {r["ID_EXPEDIENTE"] for r in inventory if r["FECHA_CALIFICACION_ISO"] == SENTINEL_ISO}
    assert len(raw) == 806
    assert raw == iso


def test_no_other_date_column_carries_the_sentinel(inventory: list[dict[str, str]]) -> None:
    for column in ("FECHA_PRESENTACION_ISO", "FECHA_MODIFICACION_ISO"):
        assert SENTINEL_ISO not in {r[column] for r in inventory}
    assert all(r["FECHA_PRESENTACION_ISO"] for r in inventory)


def test_expediente_ids_are_two_to_ten_digits(inventory: list[dict[str, str]]) -> None:
    assert {len(r["ID_EXPEDIENTE"]) for r in inventory} == set(range(2, 11)) - {8}


def test_whole_degree_points_documented_as_placeholders(inventory: list[dict[str, str]]) -> None:
    def whole(value: str) -> bool:
        return abs(float(value) - round(float(value))) < 1e-5

    assert sum(whole(r["LON"]) and whole(r["LAT"]) for r in inventory) == 483


def test_both_geojsons_hold_the_same_projects_as_the_csv(inventory: list[dict[str, str]]) -> None:
    csv_ids = {r["ID_EXPEDIENTE"] for r in inventory}
    full = _features("proyectos_seia.geojson")
    reduced = _features("proyectos_seia_map.geojson")
    assert len(full) == len(reduced) == 30002
    assert {f["properties"]["ID_EXPEDIENTE"] for f in full} == csv_ids
    assert {f["properties"]["id"] for f in reduced} == csv_ids
    assert {f["geometry"]["type"] for f in full + reduced} == {"Point"}


def test_ids_are_strings_in_every_file(inventory: list[dict[str, str]]) -> None:
    reduced = _features("proyectos_seia_map.geojson")
    full = _features("proyectos_seia.geojson")
    geometries = _features("geometrias/proyecto_2147933035_eia_geometrias.geojson")
    assert all(isinstance(f["properties"]["id"], str) for f in reduced)
    assert all(isinstance(f["properties"]["ID_EXPEDIENTE"], str) for f in full)
    assert all(isinstance(f["properties"]["ID_PROY"], str) for f in geometries)
    assert all(r["ID_EXPEDIENTE"].isdigit() for r in inventory)


def test_map_geojson_keeps_the_schema_the_prototype_reads() -> None:
    reduced = _features("proyectos_seia_map.geojson")
    assert all(set(f["properties"]) == MAP_KEYS for f in reduced)
    assert Counter(f["properties"]["via"] for f in reduced) == {"DIA": 28408, "EIA": 1594}


def test_map_points_match_the_csv_coordinates(inventory: list[dict[str, str]]) -> None:
    by_id = {r["ID_EXPEDIENTE"]: r for r in inventory}
    for f in _features("proyectos_seia_map.geojson")[:500]:
        lon, lat = f["geometry"]["coordinates"]
        row = by_id[f["properties"]["id"]]
        assert (lon, lat) == (float(row["LON"]), float(row["LAT"]))


def test_example_geometries_join_to_the_inventory(inventory: list[dict[str, str]]) -> None:
    geometries = _features("geometrias/proyecto_2147933035_eia_geometrias.geojson")
    assert len(geometries) == 342
    assert {f["geometry"]["type"] for f in geometries} == {"Polygon"}
    assert Counter(f["properties"]["_layer_id"] for f in geometries) == {16: 341, 71: 1}
    assert {f["properties"]["ID_PROY"] for f in geometries} == {EXPEDIENTE}
    assert EXPEDIENTE in {r["ID_EXPEDIENTE"] for r in inventory}


def test_geometry_attributes_the_docs_call_empty_are_empty() -> None:
    props = [f["properties"] for f in _features("geometrias/proyecto_2147933035_eia_geometrias.geojson")]
    for name in ("PERI_M", "NOM_ABRE", "TIPOLOGIA"):
        assert all(p.get(name) is None for p in props)
    assert all("NOM_PYO" not in p for p in props if p["_layer_id"] == 71)


def test_layer_catalog_counts_per_service() -> None:
    catalog = _csv("arcgis_layers_catalog.csv")
    assert len(catalog) == 2076
    assert Counter(r["service"] for r in catalog) == {
        "Produccion/AnalisisTerritorialExternoV2": 714,
        "Produccion/AnalisisTerritorialExternoSinLimite": 714,
        "Produccion/Capas_SEIA_DIA": 322,
        "Produccion/Capas_SEIA_EIA": 322,
        "WEBServices/ProyectosSEIA": 3,
        "Produccion/EdicionPuntoRepresentativo": 1,
    }


def test_metadata_counts_agree_with_the_inventory() -> None:
    metadata = json.loads((SEED_DIR / "proyectos_seia_metadata.json").read_text(encoding="utf-8"))
    assert metadata["layers"] == {"EIA": 1594, "DIA": 28408}
    assert metadata["records_csv"] == metadata["records_geojson"] == 30002


def test_expedition_example_files_belong_to_the_inventory(inventory: list[dict[str, str]]) -> None:
    documents = _csv(f"expedientes/expediente_{EXPEDIENTE}_documentos.csv")
    timeline = _csv(f"expedientes/expediente_{EXPEDIENTE}_timeline.csv")
    files = _csv(f"expedientes/expediente_{EXPEDIENTE}_archivos.csv")
    assert (len(documents), len(timeline), len(files)) == (126, 126, 125)
    assert {r["id_expediente"] for r in timeline} == {EXPEDIENTE}
    assert {r["id_documento"] for r in files} <= {r["id_documento"] for r in documents}
    assert EXPEDIENTE in {r["ID_EXPEDIENTE"] for r in inventory}


def _seed_files() -> Iterator[Path]:
    return (p for p in SEED_DIR.rglob("*") if p.is_file())


def test_seed_holds_no_token_and_no_local_path() -> None:
    forbidden = (b"/Users/", b"token=", b"access_token", b"C:\\Users")
    offenders = [p.name for p in _seed_files() if any(marker in p.read_bytes() for marker in forbidden)]
    assert offenders == []
