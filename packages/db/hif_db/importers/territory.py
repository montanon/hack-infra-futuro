"""Regions and comunas from INE's Censo 2024 comuna layer (design §5.2).

The layer is CC BY-SA 4.0 and is read at run time from the private data submodule
(``data/seia/geodata/layers/ine/ine-comunas-2024.geojson``); none of its rows or shapes are committed.
Provinces come from the same layer (each comuna names its own). It holds 345 comunas: Chile's 346th,
Antártica (12202), has no outline in it and is added here without
one, so that foreign keys to it never fail.
"""

import json
from collections.abc import Iterator, Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Final

from sqlalchemy import func

from hif_db.importers._hash import content_sha256
from hif_db.importing import SourceRecord
from hif_db.models import Comuna, DataSource, Provincia, Region
from hif_db.repositories import ComunaRepository, ProvinciaRepository, RegionRepository
from hif_db.text import name_key

SOURCE: Final = DataSource(
    slug="ine-censo-2024",
    title="Censo 2024: comunas (INE)",
    kind="file",
    publisher="Instituto Nacional de Estadísticas (INE)",
    url="https://services5.arcgis.com/hUyD8u3TeZLKPe4T/arcgis/rest/services/Censo2024_v2/FeatureServer/11",
    licence="CC BY-SA 4.0",
    personal_data_note="None: comuna outlines and aggregate census counts.",
)
TABLES: Final = (RegionRepository, ProvinciaRepository, ComunaRepository)

# The labels the SEA uses (the SEIA snapshot's REGION column), so the two join exactly.
ROMAN: Final = {
    1: "I", 2: "II", 3: "III", 4: "IV", 5: "V", 6: "VI", 7: "VII", 8: "VIII",
    9: "IX", 10: "X", 11: "XI", 12: "XII", 13: "RM", 14: "XIV", 15: "XV", 16: "XVI",
}  # fmt: skip
# Not census variables: codes, names and the layer's own bookkeeping.
NOT_CENSUS: Final = frozenset({"CUT", "COD_REGION", "COD_PROVINCIA", "OBJECTID", "Shape__Area", "Shape__Length"})
# Spelled as INE spells the rest of the layer.
ANTARTICA: Final[dict[str, Any]] = {
    "CUT": 12202,
    "COMUNA": "ANTÁRTICA",
    "COD_REGION": 12,
    "REGION": "MAGALLANES Y DE LA ANTÁRTICA CHILENA",
    "COD_PROVINCIA": 122,
}


def cut(code: int | str) -> str:
    """The five-digit CUT: INE ships it as an integer (1101 is ``"01101"``)."""
    return str(int(code)).zfill(5)


@dataclass(frozen=True)
class TerritoryAdapter:
    """One record per comuna, carrying its comuna and its region (repeated per comuna; the runner
    keeps one per batch)."""

    path: Path
    data_source_slug: str = SOURCE.slug
    version: str = "1"

    def records(self) -> Iterator[SourceRecord]:
        layer = json.loads(self.path.read_text(encoding="utf-8"))
        seen: set[str] = set()
        for feature in layer["features"]:
            props: Mapping[str, Any] = feature["properties"]
            seen.add(cut(props["CUT"]))
            yield self._record(props, feature["geometry"])
        if cut(ANTARTICA["CUT"]) not in seen:
            yield self._record(ANTARTICA, None)

    def _record(self, props: Mapping[str, Any], geometry: Mapping[str, Any] | None) -> SourceRecord:
        code = cut(props["CUT"])
        region_code = int(props["COD_REGION"])
        census = {k: v for k, v in props.items() if k not in NOT_CENSUS and isinstance(v, int | float)}
        shape = json.dumps(geometry, sort_keys=True) if geometry is not None else None
        region = Region(code=region_code, name=props["REGION"], roman=ROMAN[region_code])
        region.content_sha256 = content_sha256(
            self.version, {"code": region_code, "name": region.name, "roman": region.roman}
        )
        comuna = Comuna(
            cut=code,
            region_code=region_code,
            provincia_code=int(props["COD_PROVINCIA"]),
            name=props["COMUNA"],
            name_key=name_key(props["COMUNA"]),
            geom=_multipolygon(shape) if shape is not None else None,
            census=census,
        )
        comuna.content_sha256 = content_sha256(
            self.version,
            {
                "cut": code,
                "region_code": region_code,
                "provincia_code": comuna.provincia_code,
                "name": comuna.name,
                "name_key": comuna.name_key,
                "geom": shape,
                "census": census,
            },
        )
        payload = {k: v for k, v in props.items() if not isinstance(v, int | float) or k in NOT_CENSUS}
        rows: tuple[Region | Provincia | Comuna, ...] = (region, comuna)
        if "PROVINCIA" in props:  # Antártica, added by hand, names no province: the layer's other comunas do
            provincia = Provincia(
                code=int(props["COD_PROVINCIA"]),
                region_code=region_code,
                name=props["PROVINCIA"],
                name_key=name_key(props["PROVINCIA"]),
            )
            provincia.content_sha256 = content_sha256(
                self.version, {"code": provincia.code, "region_code": region_code, "name": provincia.name}
            )
            rows = (region, provincia, comuna)
        return SourceRecord(source_ref=code, payload=payload, rows=rows)


def _multipolygon(geojson: str) -> Any:
    """The outline as a MultiPolygon in SRID 4326, built in the database (INE ships Polygons and
    MultiPolygons; the column takes one type)."""
    return func.ST_Multi(func.ST_SetSRID(func.ST_GeomFromGeoJSON(geojson), 4326))
