"""Every SEIA project as a point, from e-SEIA's own "Descargar KMZ" export (no token needed).

The export returns whatever the PHP session last searched, so an empty search runs first in
the same cookie session. Only the expediente id, the project name, the style (instrument and
status) and the point are kept: the popup page behind each point names the titular, who can be
a natural person, and nothing from it or any other KML field reaches the layer.
"""

import html
import io
import json
import logging
import re
import zipfile
from pathlib import Path

from scripts.geodata.http import JSON, Fetcher

logger = logging.getLogger(__name__)

SEIA = "https://seia.sea.gob.cl"
MIN_KMZ_BYTES = 10_000  # the full export is about 1.2 MB; a few bytes means an empty session


def _text(fragment: str) -> str:
    return html.unescape(re.sub(r"<!\[CDATA\[|\]\]>|<[^>]+>", "", fragment)).strip()


def _name(placemark: str) -> str | None:
    """`<name>` when filled; e-SEIA leaves it empty and puts the name in the description's `<b>`."""
    for pattern in (r"<name>(.*?)</name>", r"<description>.*?<b>(.*?)</b>"):
        found = re.search(pattern, placemark, re.DOTALL)
        if found and _text(found.group(1)):
            return _text(found.group(1))
    return None


def _kml_text(kmz: bytes) -> str:
    with zipfile.ZipFile(io.BytesIO(kmz)) as archive:
        raw = archive.read(next(n for n in archive.namelist() if n.endswith(".kml")))
    declared = re.match(rb'<\?xml[^>]*encoding="([^"]+)"', raw)
    return raw.decode(declared.group(1).decode() if declared else "utf-8", "replace")


def kmz_to_geojson(kmz: bytes) -> JSON:
    features: list[JSON] = []
    for placemark in re.findall(r"<Placemark[^>]*>(.*?)</Placemark>", _kml_text(kmz), re.DOTALL):
        point = re.search(r"<coordinates>\s*([-\d.]+),([-\d.]+)", placemark)
        if not point:
            continue
        expediente = re.search(r"info\.php\?id=(\d+)", placemark)
        style = re.search(r"<styleUrl>#?(.*?)</styleUrl>", placemark)
        features.append(
            {
                "type": "Feature",
                "geometry": {"type": "Point", "coordinates": [float(point.group(1)), float(point.group(2))]},
                "properties": {
                    "id_expediente": int(expediente.group(1)) if expediente else None,
                    "nombre": _name(placemark),
                    "estilo": style.group(1).strip() if style else "",
                },
            }
        )
    return {"type": "FeatureCollection", "source": f"{SEIA}/mapa/generarKMZ.php", "features": features}


def download_projects(fetch: Fetcher, out: Path) -> int:
    """Write raw/sea/seia_proyectos.kmz and layers/sea/seia_proyectos.geojson; return the count."""
    fetch.get(f"{SEIA}/busqueda/buscarProyectoResumen.php?nombre=", timeout=120)
    fetch.get(f"{SEIA}/busqueda/buscarProyectoResumenAction.php?offset=1&limit=10", timeout=120)
    kmz = fetch.get(f"{SEIA}/mapa/generarKMZ.php?validado=1", timeout=300)
    if len(kmz) < MIN_KMZ_BYTES:
        raise RuntimeError(f"KMZ of {len(kmz)} bytes: the session search did not register")
    collection = kmz_to_geojson(kmz)
    raw = out / "raw" / "sea" / "seia_proyectos.kmz"
    layer = out / "layers" / "sea" / "seia_proyectos.geojson"
    for path in (raw, layer):
        path.parent.mkdir(parents=True, exist_ok=True)
    raw.write_bytes(kmz)
    layer.write_text(json.dumps(collection, ensure_ascii=False))
    logger.info("ok   %s (%d projects)", layer, len(collection["features"]))
    return len(collection["features"])
