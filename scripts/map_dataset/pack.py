"""Assemble the map's compact dataset from the three parsed sources.

Shape of the written ``projects.json`` (kept small on purpose: 29k projects should not repeat
comuna and sector strings): a string table per repeated field, plus one array per project in a
fixed column order, so the frontend reads ``columns`` once and zips it with each row.

    {
      "columns": ["id", "name", "lon", "lat", "instrument", "status", "comuna", "sector", "year",
                  "location_suspect"],
      "comunas": ["Santiago", "Antofagasta", ...],
      "sectors": ["Minería", "Pesca y Acuicultura", ...],
      "rows": [[10, "Instalación Fibra Optica (...)", -69.53, -18.34, "DIA", "aprobado", 2, null, null,
                false], ...]
    }

``comuna``/``sector`` are indexes into the ``comunas``/``sectors`` tables, or ``null`` when SNIFA
has no matching row. ``instrument``, ``status`` and ``year`` are ``null`` when unknown; never an
empty string or a ``0`` standing in for "unknown" (a real year is never ``0``).
``location_suspect`` is ``true`` when the territorial validation
(:mod:`scripts.map_dataset.territory`) could not reconcile the coordinate with Chile's territory
plus its marine buffer (HIF-70); the row stays, with the published coordinates untouched —
flagged, never corrected.
"""

from collections.abc import Callable
from dataclasses import dataclass

from scripts.map_dataset.geojson import ProjectPoint
from scripts.map_dataset.snifa import Enrichment
from scripts.map_dataset.status import parse_estilo

COLUMNS = [
    "id",
    "name",
    "lon",
    "lat",
    "instrument",
    "status",
    "comuna",
    "sector",
    "year",
    "location_suspect",
]

Row = list[int | str | float | bool | None]


@dataclass(frozen=True)
class Dataset:
    """The packed dataset plus the counts the manifest reports."""

    comunas: list[str]
    sectors: list[str]
    rows: list[Row]
    total: int
    with_comuna: int
    with_sector: int
    with_year: int
    unknown_status: int
    location_suspect: int


class _StringTable:
    """Intern strings, keeping first-seen order, and hand back their index."""

    def __init__(self) -> None:
        self._index: dict[str, int] = {}
        self.values: list[str] = []

    def intern(self, value: str | None) -> int | None:
        if value is None:
            return None
        if value not in self._index:
            self._index[value] = len(self.values)
            self.values.append(value)
        return self._index[value]


def build_dataset(
    points: list[ProjectPoint],
    names: dict[int, str],
    enrichment: dict[int, Enrichment],
    in_territory: Callable[[float, float], bool],
) -> Dataset:
    """Join the GeoJSON points, the KMZ names and the SNIFA enrichment into one :class:`Dataset`.

    ``in_territory`` is the territorial validation (:meth:`Territory.covers`): a point it
    rejects is packed with ``location_suspect`` true, its coordinates unmodified.
    """
    comunas = _StringTable()
    sectors = _StringTable()
    rows: list[Row] = []
    with_comuna = with_sector = with_year = unknown_status = location_suspect = 0

    for point in points:
        status = parse_estilo(point.estilo)
        if status.status is None:
            unknown_status += 1
        extra = enrichment.get(point.expediente_id)
        comuna_idx = comunas.intern(extra.comuna if extra else None)
        sector_idx = sectors.intern(extra.sector if extra else None)
        year = extra.year if extra else None
        with_comuna += comuna_idx is not None
        with_sector += sector_idx is not None
        with_year += year is not None
        suspect = not in_territory(point.lon, point.lat)
        if suspect:
            location_suspect += 1

        rows.append(
            [
                point.expediente_id,
                names.get(point.expediente_id) or None,
                point.lon,
                point.lat,
                status.instrument,
                status.status,
                comuna_idx,
                sector_idx,
                year,
                suspect,
            ]
        )

    return Dataset(
        comunas=comunas.values,
        sectors=sectors.values,
        rows=rows,
        total=len(points),
        with_comuna=with_comuna,
        with_sector=with_sector,
        with_year=with_year,
        unknown_status=unknown_status,
        location_suspect=location_suspect,
    )
