"""The environmental capture turns Esri rings into GeoJSON a renderer can trust.

No test touches the network: the payloads are fixtures shaped like recorded responses.
"""

import json
from pathlib import Path

import pytest

from scripts.fetch_env_layers import (
    BASE,
    LAYERS,
    FetchError,
    fetch,
    query_url,
    rings_to_polygons,
    simplify,
    to_feature,
    write_layers,
)

LAYER = next(layer for layer in LAYERS if layer.key == "saturated-zones")

# Esri winds an outer ring clockwise and a hole counter-clockwise.
OUTER_CW = [[0.0, 0.0], [0.0, 1.0], [1.0, 1.0], [1.0, 0.0], [0.0, 0.0]]
HOLE_CCW = [[0.2, 0.2], [0.4, 0.2], [0.4, 0.4], [0.2, 0.4], [0.2, 0.2]]


def _signed_area(ring: list[list[float]]) -> float:
    pairs = zip(ring, [*ring[1:], ring[0]], strict=True)
    return sum((b[0] - a[0]) * (b[1] + a[1]) for a, b in pairs)


def test_an_outer_ring_comes_out_wound_the_way_geojson_asks() -> None:
    [polygon] = rings_to_polygons([OUTER_CW])
    # GeoJSON's right-hand rule is the opposite of Esri's; a renderer that trusts the
    # winding fills the shape inside out when this is skipped.
    assert _signed_area(polygon[0]) < 0


def test_a_hole_stays_a_hole_in_the_ring_that_contains_it() -> None:
    [polygon] = rings_to_polygons([OUTER_CW, HOLE_CCW])
    assert len(polygon) == 2
    assert _signed_area(polygon[0]) * _signed_area(polygon[1]) < 0


def test_two_outer_rings_become_two_polygons_not_one_with_a_hole() -> None:
    far = [[10.0, 10.0], [10.0, 11.0], [11.0, 11.0], [11.0, 10.0], [10.0, 10.0]]
    assert len(rings_to_polygons([OUTER_CW, far])) == 2


def test_a_hole_goes_to_the_ring_that_contains_it_not_the_one_before_it() -> None:
    # Esri groups rings by containment; nothing promises a hole follows its own exterior.
    far = [[10.0, 10.0], [10.0, 11.0], [11.0, 11.0], [11.0, 10.0], [10.0, 10.0]]
    polygons = rings_to_polygons([OUTER_CW, far, HOLE_CCW])
    with_hole = [p for p in polygons if len(p) == 2]
    assert len(with_hole) == 1
    # The hole sits inside OUTER_CW (0..1), not inside `far` (10..11).
    assert all(abs(x) <= 1 for x, _ in with_hole[0][0])


def test_a_hole_arriving_before_any_outer_ring_is_still_placed() -> None:
    polygons = rings_to_polygons([HOLE_CCW, OUTER_CW])
    assert len(polygons) == 1
    assert len(polygons[0]) == 2


def test_a_hole_inside_nothing_is_kept_rather_than_silently_lost() -> None:
    [polygon] = rings_to_polygons([HOLE_CCW])
    assert len(polygon) == 1


def test_every_ring_stays_closed_through_simplification() -> None:
    # An unclosed ring is invalid GeoJSON and a renderer may refuse the whole file.
    coastline = [[i / 900, (i % 11) / 900] for i in range(3000)]
    closed = [*coastline, coastline[0]]
    for polygon in rings_to_polygons([closed]):
        for ring in polygon:
            assert ring[0] == ring[-1]


def test_a_ring_too_small_to_be_a_polygon_is_dropped() -> None:
    assert rings_to_polygons([[[0.0, 0.0], [1.0, 1.0]]]) == []


def test_simplify_drops_points_on_a_straight_line_and_keeps_the_corners() -> None:
    straight = [[0.0, 0.0], [1.0, 0.0], [2.0, 0.0], [3.0, 0.0]]
    assert simplify(straight) == [[0.0, 0.0], [3.0, 0.0]]
    corner = [[0.0, 0.0], [1.0, 1.0], [2.0, 0.0]]
    assert simplify(corner) == corner


def test_simplify_survives_a_coastline_that_would_blow_a_recursive_stack() -> None:
    # Douglas-Peucker is usually written recursively; a basin outline is tens of thousands
    # of points, so this one is iterative.
    ring = [[i / 1000, (i % 7) / 1000] for i in range(40_000)]
    assert len(simplify(ring)) < len(ring)


def test_a_feature_keeps_the_legal_facts_and_drops_the_rest() -> None:
    attributes = {
        "nombre": "Fundicion Hernan Videla Lira",
        "saturados": "SO2 (Anhidrido sulfuroso)  diaria",
        "tipo": "Descontaminacion y Prevencion",
        "Decretos": "D.S. Nº 180 de 1995",
        "Shape_Area": 1014526724.07,
        "GlobalID": "5e3bed3b",
    }
    feature = to_feature(attributes, {"rings": [OUTER_CW]}, LAYER)
    assert feature is not None
    properties = feature["properties"]
    assert isinstance(properties, dict)
    assert properties["name"] == "Fundicion Hernan Videla Lira"
    # What it is saturated for and the decree that declared it are the point of this layer.
    assert str(properties["saturados"]).startswith("SO2")
    assert properties["decretos"] == "D.S. Nº 180 de 1995"
    assert "shape_area" not in properties
    assert "globalid" not in properties


def test_a_feature_with_no_usable_ring_is_skipped_rather_than_drawn_empty() -> None:
    assert to_feature({"nombre": "x"}, {}, LAYER) is None


def test_the_query_asks_for_wgs84_and_every_column() -> None:
    url = query_url(LAYER, offset=50)
    assert "outSR=4326" in url  # GeoJSON is only defined in WGS84
    assert "outFields=%2A" in url  # named columns answered 400 on this server
    assert "resultOffset=50" in url


def test_the_capture_refuses_to_fetch_anywhere_but_the_sma_server() -> None:
    with pytest.raises(FetchError, match="refusing to fetch outside"):
        fetch("https://example.invalid/steal")
    assert BASE.startswith("https://ideserver.sma.gob.cl/")


def test_the_manifest_names_the_source_of_every_layer(tmp_path: Path) -> None:
    collections: dict[str, dict[str, object]] = {
        layer.key: {
            "type": "FeatureCollection",
            "features": [to_feature({"nombre": "x"}, {"rings": [OUTER_CW]}, layer)],
        }
        for layer in LAYERS
    }
    write_layers(collections, out_dir=tmp_path)
    manifest = json.loads((tmp_path / "manifest.json").read_text(encoding="utf-8"))

    assert {entry["key"] for entry in manifest["layers"]} == {layer.key for layer in LAYERS}
    for entry in manifest["layers"]:
        assert entry["attribution"]
        assert entry["source"].startswith(BASE)
        assert (tmp_path / entry["file"]).is_file()
    assert "4326" in manifest["crs"]
    assert "personalData" in manifest
