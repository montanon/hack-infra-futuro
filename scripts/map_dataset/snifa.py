"""Enrich projects with SNIFA's fiscalizable-unit data (comuna, sector, filing year).

Source: ``geodata/raw/sma/UF_Instrumentos.csv`` (``;``-separated, 34k rows). ``IdSea`` is the SEIA
expediente id written as a float (``"2130833670.0"``); several SNIFA rows can share one
expediente, so this module picks the row with the lowest ``UnidadFiscalizableId`` — the file's own
sort order — deterministically, never the last row seen while iterating.

The ``Nombre`` column is never read here: the data repo's README warns it is a facility name that
is sometimes a natural person's, and the map shows the KMZ's project name instead (AGENTS.md
hard rule 4).
"""

import csv
import re
from dataclasses import dataclass
from pathlib import Path

_RCA_YEAR = re.compile(r"-(\d{4})-")


@dataclass(frozen=True)
class Enrichment:
    """The fields the map adds to a project when SNIFA has a matching row."""

    comuna: str | None
    sector: str | None
    year: int | None


def _parse_id_sea(raw: str) -> int | None:
    """Convert ``IdSea``'s float-as-text (``"2130833670.0"``) to an int, or ``None`` if blank."""
    raw = raw.strip()
    if not raw:
        return None
    try:
        return int(float(raw))
    except ValueError:
        return None


def parse_rca_year(descripcion_corta: str) -> int | None:
    """Parse the filing year out of an RCA number (``"RCA 78-2003-VI"`` -> ``2003``).

    Returns ``None`` when the text does not start with ``RCA`` or has no ``-YYYY-`` group: the
    year is unknown, never invented.
    """
    if not descripcion_corta.startswith("RCA"):
        return None
    match = _RCA_YEAR.search(descripcion_corta)
    return int(match.group(1)) if match else None


def _non_empty(value: str) -> str | None:
    value = value.strip()
    return value or None


def load_enrichment(path: Path) -> dict[int, Enrichment]:
    """Return ``{expediente_id: Enrichment}``, one entry per distinct ``IdSea`` in the CSV.

    When an expediente has several rows, the one with the lowest ``UnidadFiscalizableId`` wins,
    so the result does not depend on the order rows happen to be read in.
    """
    best_rows: dict[int, dict[str, str]] = {}
    with path.open(encoding="iso-8859-1", newline="") as handle:
        for row in csv.DictReader(handle, delimiter=";"):
            expediente_id = _parse_id_sea(row.get("IdSea", ""))
            if expediente_id is None:
                continue
            unidad_id = int(row["UnidadFiscalizableId"])
            current = best_rows.get(expediente_id)
            if current is None or unidad_id < int(current["UnidadFiscalizableId"]):
                best_rows[expediente_id] = row

    return {
        expediente_id: Enrichment(
            comuna=_non_empty(row.get("ComunaNombre", "")),
            sector=_non_empty(row.get("CategoriaEconomicaNombre", "")),
            year=parse_rca_year(row.get("DescripcionCorta", "")),
        )
        for expediente_id, row in best_rows.items()
    }
