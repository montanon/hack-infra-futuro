"""Synthetic INE-shaped comuna layers: the real one is CC BY-SA and stays out of the repository."""

import json
from pathlib import Path
from typing import Any


def square(lon: float, lat: float, half: float = 0.05) -> list[list[list[float]]]:
    w, e, s, n = lon - half, lon + half, lat - half, lat + half
    return [[[w, s], [e, s], [e, n], [w, n], [w, s]]]


def feature(
    cut: int,
    name: str,
    *,
    region: int,
    region_name: str,
    lon: float,
    lat: float,
    provincia: str = "PROVINCIA",
    multi: bool = False,
) -> dict[str, Any]:
    ring = square(lon, lat)
    geometry = {"type": "MultiPolygon", "coordinates": [ring]} if multi else {"type": "Polygon", "coordinates": ring}
    props = {
        "CUT": cut,
        "COMUNA": name,
        "COD_REGION": region,
        "REGION": region_name,
        "COD_PROVINCIA": cut // 100,
        "PROVINCIA": provincia,
        "OBJECTID": cut,
        "Shape__Area": 1.5,
        "n_per": 1000 + cut % 100,
        "prom_edad": 37.5,
    }
    return {"type": "Feature", "properties": props, "geometry": geometry}


SANTIAGO = feature(
    13101, "SANTIAGO", region=13, region_name="METROPOLITANA DE SANTIAGO", lon=-70.65, lat=-33.45, provincia="SANTIAGO"
)
LAS_CONDES = feature(
    13114, "LAS CONDES", region=13, region_name="METROPOLITANA DE SANTIAGO", lon=-70.55, lat=-33.40, multi=True
)
PUNTA_ARENAS = feature(
    12101, "PUNTA ARENAS", region=12, region_name="MAGALLANES Y DE LA ANTÁRTICA CHILENA", lon=-70.9, lat=-53.15
)
LOS_ANGELES = feature(8301, "LOS ÁNGELES", region=8, region_name="BIOBÍO", lon=-72.35, lat=-37.47, provincia="BIOBÍO")
# Public geography: Angol is a comuna of the province of Malleco, which the SEA lists as if a comuna.
ANGOL = feature(9201, "ANGOL", region=9, region_name="LA ARAUCANÍA", lon=-72.71, lat=-37.80, provincia="MALLECO")
PAIHUANO = feature(4105, "PAIHUANO", region=4, region_name="COQUIMBO", lon=-70.52, lat=-30.03, provincia="ELQUI")


def write_layer(path: Path, *features: dict[str, Any]) -> Path:
    path.write_text(json.dumps({"type": "FeatureCollection", "features": list(features)}), encoding="utf-8")
    return path
