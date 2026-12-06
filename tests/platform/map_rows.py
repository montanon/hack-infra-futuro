"""Reads ``GET /api/map/projects``' columns back as one dict per project, so tests can talk about projects."""

from typing import Any

from platform_api.api.schemas import MapProjectsOut

CODED = ("instrument", "listing_status", "typology_name", "comunas_text")
PLAIN = ("id", "seia_id", "name", "lon", "lat", "filed_year")


def map_rows(body: dict[str, Any]) -> list[dict[str, Any]]:
    """The body's projects as rows; validating it first fails the test on any drift from the contract."""
    out = MapProjectsOut.model_validate(body)
    rows: list[dict[str, Any]] = []
    for i in range(out.count):
        row: dict[str, Any] = {key: getattr(out, key)[i] for key in PLAIN}
        for key in CODED:
            column = getattr(out, key)
            code = column.codes[i]
            row[key] = None if code is None else column.values[code]
        rows.append(row)
    return rows
