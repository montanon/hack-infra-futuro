"""Read the SEA's point layer: one feature per project with a validated location.

Source: ``geodata/layers/sea/seia_proyectos.geojson`` (the private pipeline's output of the SEA's
``generarKMZ.php?validado=1`` export — "Proyectos con información de localización validada", not
every SEIA project). Its ``nombre`` property is always empty (the pipeline reads the KML's
``<name>``, itself always empty); the project name comes from :mod:`scripts.map_dataset.kml`
instead.
"""

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any


@dataclass(frozen=True)
class ProjectPoint:
    """One project's location and raw style, before the name is attached."""

    expediente_id: int
    lon: float
    lat: float
    estilo: str


def load_project_points(path: Path) -> list[ProjectPoint]:
    """Parse the GeoJSON point layer into one :class:`ProjectPoint` per feature."""
    data: dict[str, Any] = json.loads(path.read_text(encoding="utf-8"))
    points: list[ProjectPoint] = []
    for feature in data["features"]:
        properties = feature["properties"]
        lon, lat = feature["geometry"]["coordinates"]
        points.append(
            ProjectPoint(
                expediente_id=int(properties["id_expediente"]),
                lon=float(lon),
                lat=float(lat),
                estilo=str(properties.get("estilo", "")),
            )
        )
    return points
