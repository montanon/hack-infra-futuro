"""The index of every planning instrument in force (Portal IPT, MINVU), with document URLs.

An undocumented JSON API behind portalipt.minvu.cl. An unfiltered call times out (504), so it is
paged by instrument type. The ordinance PDFs are not downloaded: fetch the ones a demo needs.
"""

import json
import logging
from pathlib import Path

from scripts.geodata import SOURCE_ERRORS
from scripts.geodata.http import JSON, Fetcher
from scripts.geodata.store import write_atomic

logger = logging.getLogger(__name__)

TYPES = ("PRC", "PRI", "PRM", "PS", "PRDU")  # every type had instruments in force on 2026-12-05


def download_index(fetch: Fetcher, api_url: str, out: Path) -> list[str]:
    """Write the instruments in force as one JSON list; return the types that failed.

    Nothing is written unless every type answered: a partial index would look complete to the
    next run, which skips files that exist.
    """
    rows: list[JSON] = []
    failures: list[str] = []
    for kind in TYPES:
        page = 1
        while True:
            params: dict[str, str | int] = {
                "paginated": "true",
                "page": page,
                "perPage": 100,
                "tipo": kind,
                "estado": "Vigente",
            }
            try:
                answer = fetch.get_json(api_url, params)
            except SOURCE_ERRORS as error:
                failures.append(f"type {kind} page {page}: {error}")
                break
            rows += answer.get("data") or []
            if page >= int((answer.get("meta") or {}).get("lastPage") or 1):
                break
            page += 1
    if failures:
        return failures
    write_atomic(out, json.dumps(rows, ensure_ascii=False).encode())
    logger.info("ok   %s (%d instruments)", out, len(rows))
    return failures
