"""The national map answer, encoded once per inventory version and box.

The map is ~30k points: building and encoding them costs more than anything else the API does, and the
answer only changes when an import (or a platform write) changes an expediente or a project. So the encoded
bytes (and their gzip, made on first request) are kept per ``(box, limit)`` and dropped when
``projects.inventory_version`` moves. The ETag is derived from that version and the box, so a revalidation
costs the version check only.

The body is columnar (``MapProjectsOut``, HIF-247): one list per field, and the repetitive texts (instrument,
status, typology, comunas) as a dictionary plus a code per project. For all of Chile that is 3.4 MB instead
of 10.5 MB (0.95 MB gzipped instead of 1.6 MB), and the browser parses it in a fraction of the time."""

import gzip
import hashlib
import json
import logging
import threading
from collections.abc import Callable, Iterable
from contextlib import AbstractContextManager
from dataclasses import dataclass, field

from sqlalchemy.orm import Session

from platform_api.services import projects

log = logging.getLogger(__name__)

COORD_DECIMALS = 5  # ~1 m: far below what a map pixel shows
MAX_ENTRIES = 8  # a box is up to ~7 MB encoded; only the whole country is hot in practice
GZIP_LEVEL = 6


@dataclass
class MapAnswer:
    etag: str
    body: bytes
    gzipped: bytes | None = field(default=None)


_lock = threading.Lock()
# One build at a time: the start-up warm-up and the first visitor (or several visitors after an import)
# would otherwise each spend ~2 s building the same answer. Builds are rare; a hit never waits on this.
_build_lock = threading.Lock()
_entries: dict[tuple[str, float, float, float, float, int], MapAnswer] = {}


def clear() -> None:
    with _lock:
        _entries.clear()


def etag_for(version: str, *, west: float, south: float, east: float, north: float, limit: int) -> str:
    digest = hashlib.blake2b(f"{version}/{west}/{south}/{east}/{north}/{limit}".encode(), digest_size=12)
    return f'"{digest.hexdigest()}"'


def get(
    session: Session, *, west: float, south: float, east: float, north: float, limit: int, version: str
) -> MapAnswer:
    """The encoded answer for the box; raises ``ValueError`` for a malformed box (nothing is cached then)."""
    key = (version, west, south, east, north, limit)
    with _lock:
        hit = _entries.get(key)
    if hit is not None:
        return hit
    with _build_lock:
        with _lock:
            hit = _entries.get(key)  # built while this request waited for the build lock
        if hit is not None:
            return hit
        return _build(session, key, west=west, south=south, east=east, north=north, limit=limit, version=version)


def _build(
    session: Session,
    key: tuple[str, float, float, float, float, int],
    *,
    west: float,
    south: float,
    east: float,
    north: float,
    limit: int,
    version: str,
) -> MapAnswer:
    view = projects.in_box(session, west=west, south=south, east=east, north=north, limit=limit)
    body = json.dumps(encode(view), separators=(",", ":"), ensure_ascii=False).encode()
    answer = MapAnswer(etag_for(version, west=west, south=south, east=east, north=north, limit=limit), body)
    with _lock:
        for stale in [k for k in _entries if k[0] != version]:
            del _entries[stale]
        while len(_entries) >= MAX_ENTRIES:
            del _entries[next(iter(_entries))]
        _entries[key] = answer
    return answer


def gzipped(answer: MapAnswer) -> bytes:
    if answer.gzipped is None:
        answer.gzipped = gzip.compress(answer.body, compresslevel=GZIP_LEVEL, mtime=0)
    return answer.gzipped


def _coded(values: Iterable[str | None]) -> dict[str, list[str] | list[int | None]]:
    """A dictionary column: each distinct text once, in first-seen order, and an index (or null) per row."""
    slots: dict[str, int] = {}
    codes = [None if value is None else slots.setdefault(value, len(slots)) for value in values]
    return {"values": list(slots), "codes": codes}


def encode(view: projects.MapView) -> dict[str, object]:
    """The view as ``MapProjectsOut``'s columns; the ``i``-th entry of each list is the ``i``-th point."""
    points = view.points
    return {
        "count": len(points),
        "id": [p.project_id for p in points],
        "seia_id": [p.seia_id for p in points],
        "name": [p.name for p in points],
        "lon": [round(p.lon, COORD_DECIMALS) for p in points],
        "lat": [round(p.lat, COORD_DECIMALS) for p in points],
        "filed_year": [p.filed_on.year if p.filed_on is not None else None for p in points],
        "instrument": _coded(p.instrument for p in points),
        "listing_status": _coded(p.listing_status for p in points),
        "typology_name": _coded(p.typology_name for p in points),
        "comunas_text": _coded(p.comunas_text for p in points),
        "truncated": view.truncated,
        "offshore": view.offshore,
    }


# The box the web map asks for (all of Chile, Rapa Nui included): web/src/features/map/data.ts `CHILE`.
NATIONAL_BOX = {"west": -110.0, "south": -56.5, "east": -66.0, "north": -17.0}


def warm(open_session: Callable[[], AbstractContextManager[Session]]) -> None:
    """Build (and gzip) the national answer ahead of the first visitor, who would otherwise wait ~2 s for it.

    Best effort: any failure (no database yet, a migration pending) is logged and the first request builds it."""
    try:
        with open_session() as session:
            version = projects.inventory_version(session)
            gzipped(get(session, **NATIONAL_BOX, limit=projects.MAX_MAP_POINTS, version=version))
    except Exception:  # a warm-up must never take the API down; the request path reports real errors
        log.warning("map cache warm-up failed; the first map request will build it", exc_info=True)
