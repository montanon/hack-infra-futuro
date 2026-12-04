"""Capture the environmental layers a SEIA project has to be read against.

A point on a map says "a project is here". What makes it mean something is the territory
underneath: is it inside a protected area, in which basin, in a commune already declared
saturated? The SEIA evaluates one file at a time and never the accumulation — these layers
are what lets the map show the accumulation it does not.

All three come from the SMA's ArcGIS server (`ideserver.sma.gob.cl`), which carries them as
official layers, so one protocol covers the lot:

| Layer | Service | Why this one |
|---|---|---|
| Basins | `Recursos_hidricos_glaciares/10` | The DGA's 136 basins: the unit water impacts are argued in |
| Saturated zones | `PlanesPrevencionDescontaminacion/0` | Areas declared saturated or latent for air, each with a decontamination plan — the legal fact behind the phrase "zona de sacrificio", rather than a hand-drawn list |

**Protected areas are missing, and not for want of asking.** `Areas_proteccion_oficial2/41`
(SNASPE) reports 107 features to a count query, but every request for their geometry fails:
HTTP 500 at five features, and a timeout with the server's own `maxAllowableOffset`
generalisation; the per-category layers (35 Parques nacionales, 39 Reservas Nacionales) fail
the same way, and eventually even `returnCountOnly` timed out. The geometries are very large
and that service does not appear able to serve them. The fallback is the MMA open-data
portal's 91 MB GeoJSON (CC0) — one download, simplified here — which is tracked separately
rather than wedged into this capture.

Two things the server forces:

* It is an **old ArcGIS**: `f=geojson` answers *"Output format not supported"*, so it is asked
  for Esri JSON and converted here. Esri rings are not GeoJSON rings — an outer ring is
  clockwise and a hole is counter-clockwise, the opposite of the right-hand rule GeoJSON asks
  for, so winding is fixed on the way out.
* `outFields` of named columns answered 400 where `outFields=*` works, so everything is asked
  for and the unwanted attributes are dropped here.

Geometry is simplified (Douglas-Peucker, in-process, no dependency) because a basin outline
drawn at survey resolution is tens of thousands of points that no screen can show.

    uv run python -m scripts.fetch_env_layers
"""

from __future__ import annotations

import json
import sys
import time
import urllib.parse
import urllib.request
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT_DIR = ROOT / "web" / "public" / "data" / "env"
CACHE_DIR = ROOT / ".cache" / "env"

BASE = "https://ideserver.sma.gob.cl/arcgis/rest/services/IDE"
USER_AGENT = "agentic-infra/0.1 (+https://github.com/montanon/agentic-infra)"
PAUSE_SECONDS = 1.0
PAGE_SIZE = 50

# About 100 m at Chile's latitudes: finer than any screen shows a national layer, coarse
# enough to cut a basin outline from tens of thousands of points to hundreds.
SIMPLIFY_DEGREES = 0.001
COORD_DECIMALS = 5


@dataclass(frozen=True)
class Layer:
    key: str
    title: str
    service: str
    layer_id: int
    # The attribute to show as the feature's name, and the rest worth keeping.
    name_field: str
    keep: tuple[str, ...]
    attribution: str


LAYERS: tuple[Layer, ...] = (
    Layer(
        key="basins",
        title="Cuencas hidrográficas (DGA)",
        service="Recursos_hidricos_glaciares",
        layer_id=10,
        name_field="NOM_CUEN",
        keep=("COD_CUEN", "AREAKM2"),
        attribution="Dirección General de Aguas, MOP (2004), via SMA IDE",
    ),
    Layer(
        key="saturated-zones",
        title="Zonas saturadas y latentes con plan de descontaminación (aire)",
        service="PlanesPrevencionDescontaminacion",
        layer_id=0,
        name_field="nombre",
        # What it is saturated for and the decree that declared it: the legal fact, not a label.
        keep=("saturados", "latentes", "tipo", "Decretos", "url_ds"),
        attribution="Ministerio del Medio Ambiente, via SMA IDE",
    ),
)


class FetchError(Exception):
    """A layer that did not come back usable; the message says which."""


def fetch(url: str) -> bytes:
    if not url.startswith(f"{BASE}/"):
        raise FetchError(f"refusing to fetch outside {BASE}: {url}")
    request = urllib.request.Request(url)  # noqa: S310 - host and scheme checked above
    request.add_header("User-Agent", USER_AGENT)
    try:
        with urllib.request.urlopen(request, timeout=180) as response:  # noqa: S310
            return bytes(response.read())
    except Exception as exc:
        raise FetchError(f"{url}: {exc}") from exc


def query_url(layer: Layer, offset: int, count: int = PAGE_SIZE) -> str:
    query = urllib.parse.urlencode(
        {
            "where": "1=1",
            # Named columns answered 400 on this server; everything works.
            "outFields": "*",
            "returnGeometry": "true",
            "outSR": "4326",
            "f": "json",
            "resultOffset": offset,
            "resultRecordCount": count,
        }
    )
    return f"{BASE}/{layer.service}/MapServer/{layer.layer_id}/query?{query}"


def cached(path: Path, url: str) -> bytes:
    if path.is_file():
        return path.read_bytes()
    payload = fetch(url)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(payload)
    time.sleep(PAUSE_SECONDS)
    return payload


# --- geometry ----------------------------------------------------------------


Point = list[float]
Ring = list[Point]
Polygon = list[Ring]
GeoJson = dict[str, object]

MIN_RING_POINTS = 3
# A GeoJSON linear ring needs four positions, the last repeating the first.
MIN_CLOSED_RING = 4


def _perpendicular_distance(point: Point, start: Point, end: Point) -> float:
    (x, y), (x1, y1), (x2, y2) = point, start, end
    dx, dy = x2 - x1, y2 - y1
    if dx == 0 and dy == 0:
        return float(((x - x1) ** 2 + (y - y1) ** 2) ** 0.5)
    return float(abs(dy * x - dx * y + x2 * y1 - y2 * x1) / ((dx * dx + dy * dy) ** 0.5))


def simplify(ring: Ring, tolerance: float = SIMPLIFY_DEGREES) -> Ring:
    """Douglas-Peucker, iterative so a 40,000-point basin cannot blow the stack."""
    if len(ring) < MIN_RING_POINTS:
        return ring
    keep = [False] * len(ring)
    keep[0] = keep[-1] = True
    stack = [(0, len(ring) - 1)]
    while stack:
        first, last = stack.pop()
        worst, worst_at = 0.0, first
        for i in range(first + 1, last):
            distance = _perpendicular_distance(ring[i], ring[first], ring[last])
            if distance > worst:
                worst, worst_at = distance, i
        if worst > tolerance:
            keep[worst_at] = True
            stack.extend([(first, worst_at), (worst_at, last)])
    return [point for point, kept in zip(ring, keep, strict=True) if kept]


def _signed_area(ring: Ring) -> float:
    return sum((b[0] - a[0]) * (b[1] + a[1]) for a, b in zip(ring, [*ring[1:], ring[0]], strict=True))


def _round(ring: Ring) -> Ring:
    return [[round(x, COORD_DECIMALS), round(y, COORD_DECIMALS)] for x, y in ring]


def _contains(ring: Ring, point: Point) -> bool:
    """Ray casting: is the point inside this ring? Winding does not matter."""
    x, y = point
    inside = False
    for (x1, y1), (x2, y2) in zip(ring, [*ring[1:], ring[0]], strict=True):
        if (y1 > y) != (y2 > y) and x < (x2 - x1) * (y - y1) / (y2 - y1) + x1:
            inside = not inside
    return inside


def rings_to_polygons(rings: list[Ring]) -> list[Polygon]:
    """
    Esri rings → GeoJSON polygons.

    Esri winds an outer ring clockwise and a hole counter-clockwise; GeoJSON's right-hand rule
    is the opposite, and a renderer that trusts the winding fills the holes. So every ring is
    reversed on the way out, and the clockwise ones open polygons.

    A hole is matched to the outer ring that **contains** it, not to whichever ring came
    before it: Esri groups rings by containment, and nothing in the format promises a hole
    follows its exterior. A hole that lands inside nothing is kept as its own polygon rather
    than dropped — the alternative is silently losing ground that is on the map.
    """
    outers: list[tuple[Ring, Polygon]] = []
    holes: list[tuple[Ring, Ring]] = []
    for ring in rings:
        simplified = _round(simplify(ring))
        if len(simplified) < MIN_CLOSED_RING:
            continue
        reversed_ring = simplified[::-1]
        if _signed_area(ring) > 0:  # clockwise in Esri: an outer ring
            outers.append((simplified, [reversed_ring]))
        else:
            holes.append((simplified, reversed_ring))

    for simplified, reversed_ring in holes:
        host = next((p for original, p in outers if _contains(original, simplified[0])), None)
        if host is None:
            outers.append((simplified, [reversed_ring]))
        else:
            host.append(reversed_ring)
    return [polygon for _, polygon in outers]


def to_feature(attributes: dict[str, object], geometry: dict[str, object], layer: Layer) -> GeoJson | None:
    raw: object = geometry.get("rings") or []
    if not isinstance(raw, list):
        return None
    polygons = rings_to_polygons(raw)
    if not polygons:
        return None
    properties: dict[str, object] = {"name": str(attributes.get(layer.name_field) or "").strip()}
    for field in layer.keep:
        value = attributes.get(field)
        if value not in (None, ""):
            properties[field.lower()] = value
    return {
        "type": "Feature",
        "properties": properties,
        "geometry": (
            {"type": "Polygon", "coordinates": polygons[0]}
            if len(polygons) == 1
            else {"type": "MultiPolygon", "coordinates": polygons}
        ),
    }


# --- capture -----------------------------------------------------------------


def fetch_layer(layer: Layer, *, log: Callable[[str], None] = print) -> GeoJson:
    features: list[GeoJson] = []
    offset = 0
    while True:
        payload = cached(CACHE_DIR / f"{layer.key}-{offset}.json", query_url(layer, offset))
        try:
            body = json.loads(payload.decode("utf-8", errors="replace"))
        except json.JSONDecodeError as exc:
            raise FetchError(f"{layer.key}: not JSON at offset {offset}: {exc}") from exc
        if "error" in body:
            raise FetchError(f"{layer.key}: {body['error']}")
        batch = body.get("features") or []
        if not batch:
            break
        for item in batch:
            feature = to_feature(item.get("attributes") or {}, item.get("geometry") or {}, layer)
            if feature:
                features.append(feature)
        log(f"  {layer.key}: {len(features)} features")
        if not body.get("exceededTransferLimit"):
            break
        offset += PAGE_SIZE
    return {"type": "FeatureCollection", "features": features}


def _count(collection: GeoJson) -> int:
    features = collection.get("features")
    return len(features) if isinstance(features, list) else 0


def write_layers(collections: dict[str, GeoJson], out_dir: Path = OUT_DIR) -> Path:
    out_dir.mkdir(parents=True, exist_ok=True)
    entries = []
    for layer in LAYERS:
        collection = collections[layer.key]
        path = out_dir / f"{layer.key}.geojson"
        path.write_text(json.dumps(collection, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
        entries.append(
            {
                "key": layer.key,
                "title": layer.title,
                "file": path.name,
                "source": f"{BASE}/{layer.service}/MapServer/{layer.layer_id}",
                "attribution": layer.attribution,
                "features": _count(collection),
                "bytes": path.stat().st_size,
            }
        )
    manifest = {
        "captured": datetime.now(tz=UTC).date().isoformat(),
        "crs": "EPSG:4326 (WGS84), as GeoJSON requires",
        "simplifiedDegrees": SIMPLIFY_DEGREES,
        "personalData": "none: these are territorial boundaries, no person appears in them",
        "layers": entries,
    }
    path = out_dir / "manifest.json"
    path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return path


def main(argv: list[str] | None = None) -> int:
    keys = set(argv or [])
    try:
        collections = {layer.key: fetch_layer(layer) for layer in LAYERS if not keys or layer.key in keys}
        if len(collections) == len(LAYERS):
            write_layers(collections)
    except FetchError as exc:
        print(f"env: {exc}", file=sys.stderr)
        return 1
    total = sum(_count(c) for c in collections.values())
    print(f"env: {total} features across {len(collections)} layers -> {OUT_DIR}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
