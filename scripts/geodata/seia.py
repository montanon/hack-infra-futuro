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
from scripts.geodata.store import write_atomic

logger = logging.getLogger(__name__)

SEIA = "https://seia.sea.gob.cl"
MIN_KMZ_BYTES = 10_000  # the full export is about 1.2 MB; a few bytes means an empty session


def _text(fragment: str) -> str:
    return html.unescape(re.sub(r"<!\[CDATA\[|\]\]>|<[^>]+>", "", fragment)).strip()


def _name(placemark: str) -> str | None:
    """`<name>` when filled; e-SEIA leaves it empty and puts the name in the description's `<b>`."""
    name = re.search(r"<name>(.*?)</name>", placemark, re.DOTALL)
    if name and _text(name.group(1)):
        return _text(name.group(1))
    # Only the description's own <b>: free text elsewhere must never become the name.
    description = re.search(r"<description>(.*?)</description>", placemark, re.DOTALL)
    bold = re.search(r"<b>(.*?)</b>", description.group(1), re.DOTALL) if description else None
    return (_text(bold.group(1)) or None) if bold else None


def _kml_text(kmz: bytes) -> str:
    with zipfile.ZipFile(io.BytesIO(kmz)) as archive:
        members = [n for n in archive.namelist() if n.endswith(".kml")]
        if not members:
            raise RuntimeError("the KMZ holds no .kml file")
        raw = archive.read(members[0])
    declared = re.match(rb"""<\?xml[^>]*encoding=["']([^"']+)["']""", raw)
    encoding = declared.group(1).decode("ascii", "replace") if declared else "utf-8"
    try:
        return raw.decode(encoding, "replace")
    except LookupError as error:
        raise ValueError(f"the KML declares an unknown encoding {encoding!r}") from error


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


def download_projects(fetch: Fetcher, site: str, out: Path) -> int:
    """Write raw/sea/seia_proyectos.kmz and layers/sea/seia_proyectos.geojson; return the count.

    The raw KMZ is kept as published. Checked 2026-12-05, it holds only names, styles, points
    and popup links, no titular. It lands in the private data folder like everything else.
    """
    fetch.get(f"{site}/busqueda/buscarProyectoResumen.php?nombre=", timeout=120)
    fetch.get(f"{site}/busqueda/buscarProyectoResumenAction.php?offset=1&limit=10", timeout=120)
    kmz = fetch.get(f"{site}/mapa/generarKMZ.php?validado=1", timeout=300)
    if len(kmz) < MIN_KMZ_BYTES:
        raise RuntimeError(f"KMZ of {len(kmz)} bytes: the session search did not register")
    collection = kmz_to_geojson(kmz)
    if not collection["features"]:
        raise RuntimeError("the export holds no projects: the KML format may have changed")
    layer = out / "layers" / "sea" / "seia_proyectos.geojson"
    write_atomic(out / "raw" / "sea" / "seia_proyectos.kmz", kmz)
    write_atomic(layer, json.dumps(collection, ensure_ascii=False).encode())
    logger.info("ok   %s (%d projects)", layer, len(collection["features"]))
    return len(collection["features"])
