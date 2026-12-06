"""Territorial validation (HIF-70): the SEA's "validated" export ships continental land-use
projects in the open Pacific (e.g. expediente 2149274883 at lon -76.55, lat -33.36, some 500 km
offshore). A point is valid inside any comuna polygon or within a 100 km marine buffer of the
nearest polygon edge — salmon-farming centres in fjords and submarine cables are legitimately
marine — and suspect anywhere else. These tests use small synthetic polygons, never the real
147 MB layer.
"""

import json
import math
from pathlib import Path

from scripts.map_dataset.territory import BUFFER_KM, KM_PER_DEG_LAT, load_territory

# The real Mirador Santa Sofía coordinates: continental land use, deep in the open Pacific.
MIRADOR_OFFSHORE = (-76.547776, -33.361024)
FJORD_AQUACULTURE = (-73.6, -42.7)
JUAN_FERNANDEZ = (-78.85, -33.62)
RAPA_NUI = (-109.42, -27.14)


def _square(cx: float, cy: float, half: float) -> list[list[float]]:
    return [
        [cx - half, cy - half],
        [cx + half, cy - half],
        [cx + half, cy + half],
        [cx - half, cy + half],
        [cx - half, cy - half],
    ]


def _write_layer(tmp_path: Path) -> Path:
    """A mainland square around the fjords plus the two island comunas, as tiny polygons."""
    mainland = _square(-73.0, -42.7, 0.4)  # lon -73.4..-72.6, lat -43.1..-42.3
    features = [
        {
            "type": "Feature",
            "geometry": {"type": "Polygon", "coordinates": [mainland]},
            "properties": {"COMUNA": "Continental"},
        },
        {
            "type": "Feature",
            "geometry": {
                "type": "MultiPolygon",
                "coordinates": [
                    [_square(*JUAN_FERNANDEZ, 0.1)],
                    [_square(*RAPA_NUI, 0.1)],
                ],
            },
            "properties": {"COMUNA": "Insular"},
        },
    ]
    path = tmp_path / "comunas.geojson"
    path.write_text(json.dumps({"type": "FeatureCollection", "features": features}), encoding="utf-8")
    return path


def test_a_point_inside_a_comuna_polygon_is_valid(tmp_path: Path) -> None:
    territory = load_territory(_write_layer(tmp_path))

    assert territory.covers(-73.0, -42.7) is True


def test_an_offshore_continental_land_project_is_suspect(tmp_path: Path) -> None:
    """The defect being fixed: lon -76.5 where -70.5/-71.5 is expected (HIF-70)."""
    territory = load_territory(_write_layer(tmp_path))

    assert territory.covers(*MIRADOR_OFFSHORE) is False


def test_a_fjord_aquaculture_centre_within_the_marine_buffer_is_valid(tmp_path: Path) -> None:
    """0.2° of longitude west of the polygon edge is ~16 km at lat -42.7: inside the buffer."""
    territory = load_territory(_write_layer(tmp_path))

    assert territory.covers(*FJORD_AQUACULTURE) is True


def test_a_point_beyond_the_marine_buffer_is_suspect(tmp_path: Path) -> None:
    """1.6 buffer-widths west of the polygon edge is outside whatever width is configured."""
    territory = load_territory(_write_layer(tmp_path))
    km_per_deg_lon = KM_PER_DEG_LAT * math.cos(math.radians(-42.7))
    lon = -73.4 - (1.6 * BUFFER_KM) / km_per_deg_lon  # the polygon's west edge is lon -73.4

    assert territory.covers(lon, -42.7) is False


def test_a_juan_fernandez_project_is_valid(tmp_path: Path) -> None:
    """The island comunas are part of the layer: far-west island projects must not be flagged."""
    territory = load_territory(_write_layer(tmp_path))

    assert territory.covers(*JUAN_FERNANDEZ) is True


def test_a_rapa_nui_project_is_valid(tmp_path: Path) -> None:
    territory = load_territory(_write_layer(tmp_path))

    assert territory.covers(*RAPA_NUI) is True


def test_a_point_in_the_open_pacific_far_from_everything_is_suspect(tmp_path: Path) -> None:
    territory = load_territory(_write_layer(tmp_path))

    assert territory.covers(-90.0, -30.0) is False


def test_a_point_outside_the_layer_latitudes_is_suspect(tmp_path: Path) -> None:
    territory = load_territory(_write_layer(tmp_path))

    assert territory.covers(-73.0, 10.0) is False
