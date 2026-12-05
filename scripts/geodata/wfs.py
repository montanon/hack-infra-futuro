"""Dump layers of a GeoServer WFS workspace (MMA) to GeoJSON files in EPSG:4326."""

import json
import logging
import re
import urllib.parse
from pathlib import Path

from scripts.geodata import SOURCE_ERRORS
from scripts.geodata.http import Fetcher
from scripts.geodata.store import exists, slug, write_atomic

logger = logging.getLogger(__name__)

# MMA layers carry a second geometry in Web Mercator; asking for it doubles the download.
SKIPPED_PROPERTIES = {"geom_3857"}


def feature_properties(schema: str, local_name: str) -> list[str]:
    """The properties to request, from a DescribeFeatureType answer."""
    names = re.findall(r'<xsd:element[^>]*name="([^"]+)"', schema)
    return [n for n in names if n != local_name and n not in SKIPPED_PROPERTIES]


def _query(base_url: str, **params: str) -> str:
    return f"{base_url}?{urllib.parse.urlencode({'service': 'WFS', 'version': '1.0.0', **params}, safe=':,')}"


def _dump(fetch: Fetcher, base_url: str, name: str, out: Path) -> None:
    local = name.split(":", 1)[1]
    schema = fetch.get(_query(base_url, request="DescribeFeatureType", typeName=name), timeout=120)
    properties = feature_properties(schema.decode("utf-8", "replace"), local)
    data = fetch.get(
        _query(
            base_url,
            request="GetFeature",
            typeName=name,
            outputFormat="application/json",
            srsName="EPSG:4326",
            propertyName=",".join(properties),
        ),
        timeout=1200,
    )
    collection = json.loads(data)
    if not isinstance(collection, dict) or "features" not in collection:
        raise RuntimeError(f"{name}: the answer is not a FeatureCollection")
    count = len(collection["features"])
    write_atomic(out, data)
    logger.info("ok   %s (%d features)", out, count)


def dump_workspace(fetch: Fetcher, base_url: str, pattern: str, out_dir: Path) -> list[str]:
    """Dump every layer of the workspace whose name matches `pattern`; return the failures."""
    capabilities = fetch.get(_query(base_url, request="GetCapabilities"), timeout=120).decode("utf-8", "replace")
    names = [n for n in re.findall(r"<Name>([^<]+)</Name>", capabilities) if ":" in n and re.search(pattern, n)]
    if not names:
        raise RuntimeError(f"no layer of {base_url} matches {pattern!r}")
    failures: list[str] = []
    for name in names:
        out = out_dir / f"{slug(name.split(':', 1)[1])}.geojson"
        if exists(out):
            logger.info("skip %s (exists)", out)
            continue
        try:
            _dump(fetch, base_url, name, out)
        except SOURCE_ERRORS as error:
            failures.append(f"{name}: {error}")
            logger.warning("FAIL %s: %s", name, error)
    return failures
