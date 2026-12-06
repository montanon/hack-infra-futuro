"""The national map answer, encoded once per inventory version and box.

The map is ~30k points: building and encoding them costs more than anything else the API does, and the
answer only changes when an import (or a platform write) changes an expediente or a project. So the encoded
bytes (and their gzip, made on first request) are kept per ``(box, limit)`` and dropped when
``projects.inventory_version`` moves. The ETag is derived from that version and the box, so a revalidation
costs the version check only."""

import gzip
import hashlib
import json
import threading
from dataclasses import dataclass, field

from sqlalchemy.orm import Session

from platform_api.services import projects

COORD_DECIMALS = 5  # ~1 m: far below what a map pixel shows
MAX_ENTRIES = 8  # a box is up to ~7 MB encoded; only the whole country is hot in practice
GZIP_LEVEL = 6


@dataclass
class MapAnswer:
    etag: str
    body: bytes
    gzipped: bytes | None = field(default=None)


_lock = threading.Lock()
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
    view = projects.in_box(session, west=west, south=south, east=east, north=north, limit=limit)
    body = json.dumps(
        {
            "projects": [
                {
                    "id": p.project_id,
                    "seia_id": p.seia_id,
                    "name": p.name,
                    "lon": round(p.lon, COORD_DECIMALS),
                    "lat": round(p.lat, COORD_DECIMALS),
                    "instrument": p.instrument,
                    "listing_status": p.listing_status,
                    "typology_name": p.typology_name,
                    "comunas_text": p.comunas_text,
                    "filed_on": p.filed_on.isoformat() if p.filed_on is not None else None,
                }
                for p in view.points
            ],
            "truncated": view.truncated,
            "offshore": view.offshore,
        },
        separators=(",", ":"),
        ensure_ascii=False,
    ).encode()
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
