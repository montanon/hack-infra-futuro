"""The kernel's SEIA inventory as map-dataset input (HIF-167).

The similares matcher runs on the kernel's ``expediente`` table, loaded from the committed seed
snapshot ``data/seed/seia/proyectos_seia.csv`` (an unmodified capture of the SEA's public ArcGIS
service, retrieved 2026-12-02 — ADR-0019; ``make import-seed`` loads exactly this file). The base
map, built from the SEA's validated-location export, is a subset: the kernel holds real projects
whose declared coordinates never passed the SEA's validation. Those rows join the map dataset
flagged ``location_unvalidated`` so a similares marker never lands on an empty map.

A kernel row carries no SNIFA comuna/sector enrichment and its coordinates are **not**
re-checked against Chile's territory (the comuna polygons live in the private pipeline,
ADR-0014): the ``location_unvalidated`` flag is exactly that honest statement — "ubicación
declarada no validada por el SEA".
"""

import csv
from dataclasses import dataclass
from datetime import date
from pathlib import Path

KERNEL_CSV_RELPATH = Path("data/seed/seia/proyectos_seia.csv")
KERNEL_SNAPSHOT_DATE = "2026-12-02"  # proyectos_seia_metadata.json: retrieved_at_utc 2026-12-02

# The statuses the SEA's own map legend buckets as `*Re*`: "rechazados, revocados, no
# calificados, desistidos o no admitidos" (scripts/map_dataset/status.py). Statuses outside the
# legend (Caducado, Abandonado, Renuncia RCA) map to unknown — never guessed (rule 10).
_NOT_APPROVED = frozenset({"Rechazado", "Revocado", "No calificado", "Desistido", "No Admitido a Tramitación"})


@dataclass(frozen=True)
class KernelProject:
    """One kernel inventory row, reduced to what the map dataset needs."""

    expediente_id: int
    name: str
    lon: float
    lat: float
    instrument: str | None
    status: str | None
    year: int | None


def _outcome(estado: str) -> str | None:
    if estado == "Aprobado":
        return "aprobado"
    if estado == "En Calificación":
        return "en_calificacion"
    if estado in _NOT_APPROVED:
        return "no_aprobado"
    return None


def _parse_year(fecha_iso: str) -> int | None:
    """The filing year of an ``YYYY-MM-DD`` ISO date, or None when there is no usable date."""
    try:
        return date.fromisoformat(fecha_iso.strip()).year
    except ValueError:
        return None


def load_kernel_inventory(csv_path: Path) -> list[KernelProject]:
    """Read the kernel snapshot CSV. Rows without a point never enter: the map cannot place them."""
    inventory: list[KernelProject] = []
    with csv_path.open(encoding="utf-8", newline="") as handle:
        for row in csv.DictReader(handle):
            lon_text = row["LON"].strip()
            lat_text = row["LAT"].strip()
            if not lon_text or not lat_text:
                continue
            via = row["VIA_EVALUACION"].strip()
            inventory.append(
                KernelProject(
                    expediente_id=int(row["ID_EXPEDIENTE"].strip()),
                    name=row["NOMBRE_PROYECTO"].strip(),
                    lon=float(lon_text),
                    lat=float(lat_text),
                    instrument=via if via in ("DIA", "EIA") else None,
                    status=_outcome(row["ESTADO_EVALUACION"].strip()),
                    year=_parse_year(row["FECHA_PRESENTACION_ISO"]),
                )
            )
    return inventory
