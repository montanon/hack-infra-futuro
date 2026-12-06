"""Validate project coordinates against Chile's territory plus a marine buffer (HIF-70).

The SEA's "localización validada" export ships continental land-use projects in the open
Pacific — the classic signature is a corrupted second longitude digit (lon -76.x/-77.x where
-70.x/-71.x is expected, e.g. expediente 2149274883 some 500 km offshore). The pipeline flags
those rows instead of reproducing the defect silently.

A point is VALID when it is inside any comuna polygon of
``geodata/layers/ine/ine-comunas-2024.geojson`` (which includes the island comunas Juan
Fernández and Rapa Nui, so island projects are not flagged) OR within a marine buffer of the
nearest polygon edge — salmon-farming centres in fjords and submarine cables are legitimately
marine. Anything else is suspect.

Stdlib only, planar equirectangular approximation scaled by the point's latitude: precision to
~1 km is plenty for a validation gate. Rather than testing 29k points against 3.8M polygon
vertices, the polygons are rasterised once onto scanline rows (0.01° apart, ~1.1 km) as
longitude spans, and the spans are dilated by the buffer; a lookup is then one binary search.
Polygon holes are treated as interior: that can only fail to flag, never falsely flag.
"""

import json
import math
from bisect import bisect_right
from dataclasses import dataclass
from pathlib import Path
from typing import Any

# Scanline rows spaced 0.01° of latitude (~1.1 km): the precision the gate needs.
ROW_DEG = 0.01
# A point this close to a comuna polygon's edge counts as on territory. 100 km, not less: the
# INE comuna polygons end at the coastline, so the salmon-farming heartland of the inner seas
# sits legitimately tens of kilometres from the nearest edge (25 km false-positives hundreds of
# real aquaculture centres), while every row of the corrupted-digit defect class lies more than
# 120 km offshore. Accepted trade-off: a genuinely wrong point 50-90 km offshore passes
# unflagged.
BUFFER_KM = 100.0
# Equirectangular scale; constant per degree of latitude, per degree of longitude scaled by
# cos(latitude). Good to ~1 km between 17°S and 56°S.
KM_PER_DEG_LAT = 111.32


@dataclass(frozen=True)
class Territory:
    """The comuna polygons rasterised to scanline rows and dilated by the marine buffer.

    ``rows[k]`` is the flat, sorted tuple of longitude spans valid at row ``k``'s latitude —
    ``(start0, end0, start1, end1, ...)``. A point is valid when its longitude falls inside one
    of its latitude row's spans: an odd ``bisect_right`` count means inside.
    """

    y0: float  # latitude of row 0's southern edge
    rows: tuple[tuple[float, ...], ...]

    def covers(self, lon: float, lat: float) -> bool:
        """True when (lon, lat) is inside a comuna polygon or within the marine buffer."""
        k = math.floor((lat - self.y0) / ROW_DEG)
        if k < 0 or k >= len(self.rows):
            return False
        return bisect_right(self.rows[k], lon) % 2 == 1


def _exterior_rings(data: dict[str, Any]) -> tuple[list[list[list[float]]], float, float]:
    """The exterior ring of every polygon part, plus the layer's latitude span."""
    rings: list[list[list[float]]] = []
    min_lat, max_lat = 90.0, -90.0
    for feature in data["features"]:
        geometry = feature["geometry"]
        parts = [geometry["coordinates"]] if geometry["type"] == "Polygon" else geometry["coordinates"]
        for part in parts:
            ring: list[list[float]] = part[0]
            rings.append(ring)
            for _x, y in ring:
                min_lat = min(min_lat, y)
                max_lat = max(max_lat, y)
    return rings, min_lat, max_lat


def _interior_spans(rings: list[list[list[float]]], y0: float, n_rows: int) -> list[list[tuple[float, float]]]:
    """Even-odd scanline fill: per row, the longitude intervals inside the polygons."""
    row_xs: list[list[float]] = [[] for _ in range(n_rows)]
    for ring in rings:
        for i in range(len(ring) - 1):
            x1, y1 = ring[i]
            x2, y2 = ring[i + 1]
            if y1 == y2:
                continue
            ymin, ymax = (y1, y2) if y1 < y2 else (y2, y1)
            slope = (x2 - x1) / (y2 - y1)
            # The ±1 slop rows cost nothing (the ``ymin <= yrow < ymax`` test rejects them)
            # and guarantee no scanline in the edge's latitude range is missed by flooring.
            k_lo = math.floor((ymin - y0) / ROW_DEG) - 1
            k_hi = math.floor((ymax - y0) / ROW_DEG) + 1
            for k in range(k_lo, k_hi + 1):
                if not 0 <= k < n_rows:
                    continue
                yrow = y0 + (k + 0.5) * ROW_DEG
                if ymin <= yrow < ymax:
                    row_xs[k].append(x1 + (yrow - y1) * slope)
    spans_rows: list[list[tuple[float, float]]] = []
    for xs in row_xs:
        xs.sort()
        spans_rows.append([(xs[i], xs[i + 1]) for i in range(0, len(xs) - 1, 2)])
    return spans_rows


def _dilate(spans_rows: list[list[tuple[float, float]]], y0: float) -> tuple[tuple[float, ...], ...]:
    """Widen each row's spans by the marine buffer, as a Euclidean disk in row units."""
    n_rows = len(spans_rows)
    row_km = ROW_DEG * KM_PER_DEG_LAT
    reach = int(BUFFER_KM / row_km) + 1
    out: list[tuple[float, ...]] = []
    for k in range(n_rows):
        lat_k = y0 + (k + 0.5) * ROW_DEG
        km_per_deg_lon = KM_PER_DEG_LAT * math.cos(math.radians(lat_k))
        widened: list[tuple[float, float]] = []
        for j in range(max(0, k - reach), min(n_rows, k + reach + 1)):
            dy_km = abs(k - j) * row_km
            if dy_km > BUFFER_KM:
                continue
            rx_deg = math.sqrt(BUFFER_KM * BUFFER_KM - dy_km * dy_km) / km_per_deg_lon
            widened.extend((a - rx_deg, b + rx_deg) for a, b in spans_rows[j])
        widened.sort()
        flat: list[float] = []
        for a, b in widened:
            if flat and a <= flat[-1]:
                flat[-1] = max(flat[-1], b)
            else:
                flat.extend((a, b))
        out.append(tuple(flat))
    return tuple(out)


def load_territory(path: Path) -> Territory:
    """Rasterise the comuna layer (~150 MB GeoJSON, loaded once) into a lookup structure."""
    data: dict[str, Any] = json.loads(path.read_text(encoding="utf-8"))
    rings, min_lat, max_lat = _exterior_rings(data)
    # Pad the latitude range so the buffer's vertical reach is representable beyond the
    # northernmost and southernmost polygon edges.
    pad = BUFFER_KM / KM_PER_DEG_LAT + ROW_DEG
    y0 = min_lat - pad
    n_rows = int((max_lat + pad - y0) / ROW_DEG) + 1
    return Territory(y0=y0, rows=_dilate(_interior_spans(rings, y0, n_rows), y0))
