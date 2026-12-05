"""Dump ArcGIS REST layers to GeoJSON files (EPSG:4326), paging through the whole layer.

Only GET queries are sent: several MINVU FeatureServers accept anonymous edits.
"""

import json
import logging
import re
from pathlib import Path

from scripts.geodata import SOURCE_ERRORS
from scripts.geodata.esri import esri_geometry
from scripts.geodata.http import JSON, Fetcher

logger = logging.getLogger(__name__)

MIN_LAYER_BYTES = 100  # a layer file smaller than this is a leftover, not a download


def slug(name: str) -> str:
    return re.sub(r"[^A-Za-z0-9_-]+", "_", name).strip("_")


def exists(out: Path, min_bytes: int = MIN_LAYER_BYTES) -> bool:
    return out.exists() and out.stat().st_size > min_bytes


def _object_id_field(meta: JSON) -> str:
    if meta.get("objectIdField"):
        return str(meta["objectIdField"])
    oid = (f["name"] for f in meta.get("fields") or [] if f.get("type") == "esriFieldTypeOID")
    return next(oid, "OBJECTID")


def _page(fetch: Fetcher, layer_url: str, *, oid: str, offset: int, size: int, geojson: bool) -> JSON:
    params: dict[str, str | int] = {
        "where": "1=1",
        "outFields": "*",
        "outSR": 4326,
        "orderByFields": oid,
        "resultOffset": offset,
        "resultRecordCount": size,
        "f": "geojson" if geojson else "json",
    }
    answer = fetch.get_json(f"{layer_url}/query", params)
    if "error" in answer:
        raise RuntimeError(f"server error: {answer['error']}")
    return answer


def _as_geojson(feature: JSON) -> JSON:
    return {
        "type": "Feature",
        "properties": feature.get("attributes", {}),
        "geometry": esri_geometry(feature.get("geometry")),
    }


def _query_all(fetch: Fetcher, layer_url: str, meta: JSON) -> list[JSON]:
    oid = _object_id_field(meta)
    size = int(meta.get("maxRecordCount") or 1000)
    geojson = "geojson" in str(meta.get("supportedQueryFormats") or "").lower()
    features: list[JSON] = []
    previous_first: JSON | None = None
    while True:
        try:
            answer = _page(fetch, layer_url, oid=oid, offset=len(features), size=size, geojson=geojson)
        except SOURCE_ERRORS:
            if not geojson:
                raise
            geojson = False  # some servers list GeoJSON and then refuse it
            continue
        batch = answer.get("features") or []
        if batch and batch[0] == previous_first:
            raise RuntimeError(f"{layer_url} ignores resultOffset: the same page came back twice")
        previous_first = batch[0] if batch else None
        features += batch if geojson else [_as_geojson(f) for f in batch]
        exceeded = answer.get("exceededTransferLimit") or (answer.get("properties") or {}).get("exceededTransferLimit")
        if not batch or (not exceeded and len(batch) < size):
            return features


def dump_layer(fetch: Fetcher, layer_url: str, out: Path) -> int | None:
    """Write the layer as a FeatureCollection; return its feature count, or None if skipped."""
    if exists(out):
        logger.info("skip %s (exists)", out)
        return None
    meta = fetch.get_json(layer_url, {"f": "json"})
    if meta.get("type") not in (None, "Feature Layer", "Table"):
        logger.info("skip %s (a %s, not a feature layer)", layer_url, meta.get("type"))
        return None
    features = _query_all(fetch, layer_url, meta)
    out.parent.mkdir(parents=True, exist_ok=True)
    collection = {"type": "FeatureCollection", "name": meta.get("name"), "source": layer_url, "features": features}
    out.write_text(json.dumps(collection, ensure_ascii=False))
    logger.info("ok   %s (%d features)", out, len(features))
    return len(features)


def dump_service(fetch: Fetcher, service_url: str, out_dir: Path, pattern: str) -> list[str]:
    """Dump every layer of a MapServer or FeatureServer whose name matches `pattern`.

    One failing layer does not stop the others; the failures are returned.
    """
    service = fetch.get_json(service_url, {"f": "json"})
    failures: list[str] = []
    for layer in service.get("layers") or []:
        if layer.get("subLayerIds") or not re.search(pattern, layer["name"]):
            continue  # group layers hold no features
        out = out_dir / f"{layer['id']:02d}_{slug(layer['name'])}.geojson"
        try:
            dump_layer(fetch, f"{service_url}/{layer['id']}", out)
        except SOURCE_ERRORS as error:
            failures.append(f"layer {layer['id']} {layer['name']}: {error}")
            logger.warning("FAIL layer %s %s: %s", layer["id"], layer["name"], error)
    return failures
