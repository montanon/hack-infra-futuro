"""Esri JSON geometry to GeoJSON, for ArcGIS servers that refuse `f=geojson` (SMA 10.3, MOP 10.2)."""

from collections.abc import Sequence
from itertools import pairwise
from typing import Any

from scripts.geodata.http import JSON

Ring = Sequence[Sequence[float]]


def _signed_area(ring: Ring) -> float:
    """Twice the shoelace area: negative for a clockwise ring."""
    return sum(x0 * y1 - x1 * y0 for (x0, y0, *_), (x1, y1, *_) in pairwise(ring))


def _polygons(rings: Sequence[Ring]) -> list[list[Ring]]:
    """Esri lists outer rings clockwise, each followed by its holes (counter-clockwise)."""
    polygons: list[list[Ring]] = []
    for ring in rings:
        if _signed_area(ring) <= 0 or not polygons:
            polygons.append([ring])
        else:
            polygons[-1].append(ring)
    return polygons


# Any: an Esri geometry object straight from a server's JSON answer.
def esri_geometry(geometry: dict[str, Any] | None) -> JSON | None:
    if not geometry or geometry.get("x", 0) is None:
        return None
    if "x" in geometry:
        return {"type": "Point", "coordinates": [geometry["x"], geometry["y"]]}
    if "rings" in geometry:
        return {"type": "MultiPolygon", "coordinates": _polygons(geometry["rings"])}
    for key, kind in (("points", "MultiPoint"), ("paths", "MultiLineString")):
        if key in geometry:
            return {"type": kind, "coordinates": geometry[key]}
    return None
