"""Capture real SEIA projects, with their coordinates, from the SEA's public search.

The SEIA has no documented API (corpus `seia/systems-and-data.md`), but its search page is a
DataTables view backed by two endpoints that answer plain HTTP, found by reading the page:

* ``busqueda/buscarProyectoResumenAction.php`` returns the result rows as **JSON** —
  expediente id, name, region, commune, DIA or EIA, status, filing date, investment.
* ``mapa/generarKMZ.php?validado=1`` returns the **georeferenced** points of the search that
  is currently in the session, as a KMZ (a zipped KML), one placemark per project carrying
  its expediente id and its coordinates.

Both need a session cookie from the search form and a browser-like ``User-Agent``; without
them the server answers 500 or closes the connection, which is why earlier attempts in the
corpus were recorded as "no automated access". One search plus two reads per region covers
the country, so the whole capture is a few dozen requests.

Politeness and the law of the land, from the SEA's terms (corpus): the service is "gratuito y
público" but says nothing about automated access, so this waits between requests, identifies
itself, and caches every response to disk so a re-run costs nothing.

**No personal data.** The rows carry ``TITULAR``, the proponent, which can be a natural
person. This repository is public (AGENTS.md §7), so that field is dropped on the way in, not
later: see ``DROPPED_FIELDS``.

    uv run python -m scripts.fetch_seia_projects --region 13      one region, for a quick look
    uv run python -m scripts.fetch_seia_projects                  every region (the capture)
"""

from __future__ import annotations

import argparse
import io
import json
import re
import sys
import time
import urllib.parse
import urllib.request
import zipfile
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import UTC, datetime
from http.cookiejar import CookieJar
from pathlib import Path
from typing import TypedDict

ROOT = Path(__file__).resolve().parents[1]
OUT_DIR = ROOT / "web" / "public" / "data"

# The order of every positional row in the dataset; the browser decodes by this.
COLUMNS = [
    "id",
    "name",
    "region",
    "comuna",
    "status",
    "typology",
    "isEIA",
    "year",
    "lon",
    "lat",
    "investmentMMUSD",
]
CACHE_DIR = ROOT / ".cache" / "seia"

BASE = "https://seia.sea.gob.cl"
SEARCH_FORM = f"{BASE}/busqueda/buscarProyecto.php"
SEARCH_POST = f"{BASE}/busqueda/buscarProyectoResumen.php"
ROWS_JSON = f"{BASE}/busqueda/buscarProyectoResumenAction.php"
KMZ = f"{BASE}/mapa/generarKMZ.php?validado=1"

# Identifies the client and points at the repository, so an administrator who sees it in a log
# knows who to contact. A browser product token is still needed: the server rejects the rest.
USER_AGENT = (
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 "
    "Safari/537.36 agentic-infra/0.1 (+https://github.com/montanon/agentic-infra)"
)
PAUSE_SECONDS = 1.5
PAGE_SIZE = 100

# Chile's 16 regions, by the code the form uses.
REGION_CODES = [str(n) for n in range(1, 17)]

# Dropped on the way in. `TITULAR` can name a natural person and this repository is public.
DROPPED_FIELDS = ("TITULAR", "ENCARGADO")


class Project(TypedDict):
    """One captured project, before it is folded into the columnar dataset."""

    id: str
    name: str
    region: str
    comuna: str
    instrument: str
    status: str
    filed: str
    typology: str
    investmentMMUSD: float | None
    position: list[float]


class FetchError(Exception):
    """A request that did not come back usable; the message says which."""


@dataclass
class Session:
    """One cookie jar, reused for every request, because the KMZ follows the last search."""

    opener: urllib.request.OpenerDirector = field(
        default_factory=lambda: urllib.request.build_opener(urllib.request.HTTPCookieProcessor(CookieJar()))
    )

    def _request(self, url: str, data: bytes | None = None, referer: str = SEARCH_FORM) -> bytes:
        # Only ever https, only ever this host: a redirect or a typo must not turn into a
        # `file:` read (ruff S310), and this client has no business anywhere else.
        if not url.startswith(f"{BASE}/"):
            raise FetchError(f"refusing to fetch outside {BASE}: {url}")
        request = urllib.request.Request(url, data=data)  # noqa: S310 - host and scheme checked above
        request.add_header("User-Agent", USER_AGENT)
        request.add_header("Referer", referer)
        if data is not None:
            request.add_header("Content-Type", "application/x-www-form-urlencoded")
            request.add_header("Origin", BASE)
            request.add_header("X-Requested-With", "XMLHttpRequest")
        try:
            with self.opener.open(request, timeout=120) as response:
                return bytes(response.read())
        except Exception as exc:  # urllib raises a wide family; the caller only needs the cause
            raise FetchError(f"{url}: {exc}") from exc

    def get(self, url: str, referer: str = SEARCH_FORM) -> bytes:
        return self._request(url, referer=referer)

    def post(self, url: str, form: dict[str, str], referer: str = SEARCH_FORM) -> bytes:
        return self._request(url, urllib.parse.urlencode(form).encode(), referer)


def page_offset(page: int, limit: int = PAGE_SIZE) -> int:
    """
    The endpoint's ``offset`` counts **tens of rows**, not rows and not pages: the page builds
    it as ``(start / 10) + 1`` whatever the page size. Advancing it by one with ``limit=100``
    therefore re-reads 90 rows and moves on by 10 — the whole Metropolitana would take 520
    requests instead of 53.
    """
    return (page - 1) * (limit // 10) + 1


def search_form(region: str, offset: int = 1, limit: int = PAGE_SIZE) -> dict[str, str]:
    """Every field the endpoint expects; the blanks matter, it does not default them."""
    return {
        "nombre": "",
        "titular": "",
        "folio": "",
        "selectRegion": region,
        "selectComuna": "",
        "tipoPresentacion": "Ambos",
        "projectStatus": "",
        "PresentacionMin": "",
        "PresentacionMax": "",
        "CalificaMin": "",
        "CalificaMax": "",
        "sectores_economicos": "",
        "razoningreso": "",
        "id_tipoexpediente": "",
        "offset": str(offset),
        "limit": str(limit),
    }


def parse_rows(payload: bytes) -> tuple[list[dict[str, object]], int]:
    """(rows, total). The endpoint declares ISO-8859-1 and means it."""
    try:
        body = json.loads(payload.decode("latin-1"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise FetchError(f"rows endpoint did not return JSON: {exc}") from exc
    if not body.get("status"):
        raise FetchError("rows endpoint reported status false")
    return body.get("data") or [], int(body.get("recordsTotal") or 0)


# One placemark holds the expediente id inside an iframe URL and the point in `coordinates`.
PLACEMARK = re.compile(r"<Placemark>(.*?)</Placemark>", re.DOTALL)
PLACEMARK_ID = re.compile(r"info\.php\?id=(\d+)")
PLACEMARK_POINT = re.compile(r"<coordinates>\s*(-?[\d.]+)\s*,\s*(-?[\d.]+)")


def parse_points(kmz: bytes) -> dict[str, tuple[float, float]]:
    """Expediente id → (longitude, latitude), from the KMZ of the search in session."""
    try:
        with zipfile.ZipFile(io.BytesIO(kmz)) as archive:
            name = next((n for n in archive.namelist() if n.endswith(".kml")), None)
            if name is None:
                raise FetchError("KMZ holds no .kml")
            kml = archive.read(name).decode("utf-8", errors="replace")
    except zipfile.BadZipFile as exc:
        raise FetchError(f"KMZ is not a zip: {exc}") from exc

    points: dict[str, tuple[float, float]] = {}
    for placemark in PLACEMARK.findall(kml):
        identifier = PLACEMARK_ID.search(placemark)
        point = PLACEMARK_POINT.search(placemark)
        if identifier and point:
            points[identifier.group(1)] = (float(point.group(1)), float(point.group(2)))
    return points


def to_project(row: dict[str, object], point: tuple[float, float]) -> Project:
    """One row plus its point, keeping only what the map shows. No proponent, ever."""

    def text(key: str) -> str:
        value = row.get(key, "")
        return value if isinstance(value, str) else ""

    return {
        "id": text("EXPEDIENTE_ID"),
        "name": text("EXPEDIENTE_NOMBRE"),
        "region": text("REGION_NOMBRE"),
        "comuna": text("COMUNA_NOMBRE"),
        "instrument": text("WORKFLOW_DESCRIPCION"),
        "status": text("ESTADO_PROYECTO"),
        "filed": text("FECHA_PRESENTACION_FORMAT"),
        "typology": text("DESCRIPCION_TIPOLOGIA"),
        "investmentMMUSD": _number(row.get("INVERSION_MM")),
        "position": [point[0], point[1]],
    }


def _year(filed: str) -> int | None:
    """`dd/mm/yyyy` → year. None when e-SEIA left the date blank."""
    day, _, rest = filed.partition("/")
    month, _, year = rest.partition("/")
    return int(year) if day and month and year.isdigit() else None


def _number(value: object) -> float | None:
    try:
        return round(float(str(value)), 4)
    except (TypeError, ValueError):
        return None


def cached(path: Path, produce: Callable[[], bytes]) -> bytes:
    """Read from the cache, or fetch once and keep it. A re-run costs the network nothing."""
    if path.is_file():
        return path.read_bytes()
    payload = produce()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(payload)
    time.sleep(PAUSE_SECONDS)
    return payload


def _reader(session: Session, region: str, offset: int) -> Callable[[], bytes]:
    """A closure over this page's offset; defining it in the loop would capture the last one."""
    return lambda: session.post(ROWS_JSON, search_form(region, offset), referer=SEARCH_POST)


def fetch_region(session: Session, region: str, *, log: Callable[[str], None] = print) -> list[Project]:
    """Every georeferenced project of one region, rows joined to points by expediente id."""
    session.get(SEARCH_FORM)
    session.post(SEARCH_POST, search_form(region), referer=SEARCH_FORM)

    rows: dict[str, dict[str, object]] = {}
    total = None
    page = 1
    while True:
        read = _reader(session, region, page_offset(page))
        batch, reported = parse_rows(cached(CACHE_DIR / f"rows-{region}-{page}.json", read))
        total = reported if total is None else total
        fresh: dict[str, dict[str, object]] = {
            str(row["EXPEDIENTE_ID"]): row for row in batch if str(row["EXPEDIENTE_ID"]) not in rows
        }
        if not fresh:  # the endpoint repeats the last page instead of returning empty
            break
        rows.update(fresh)
        log(f"  region {region}: page {page}, {len(rows)}/{total} rows")
        if len(rows) >= total:
            break
        page += 1

    points = parse_points(cached(CACHE_DIR / f"points-{region}.kmz", lambda: session.get(KMZ, referer=SEARCH_POST)))
    log(f"  region {region}: {len(points)} georeferenced of {len(rows)}")
    return [to_project(row, points[rid]) for rid, row in rows.items() if rid in points]


def write_dataset(projects: list[Project], regions: list[str], out_dir: Path = OUT_DIR) -> Path:
    """
    Write the capture in a columnar shape, because the obvious one does not fit.

    28,605 projects as a list of objects is 14 MB: the keys repeat 28,605 times, and so do the
    16 region names, the ~346 commune names and the ~200 typologies. Committing that to a
    public repository would weigh on every clone forever. Here each repeated string is written
    once into a table and referenced by index, and each project is a positional row, which
    costs one decoding step in the browser (`map/projectSource.ts`) and about a fifth of the
    bytes. The expediente URL is dropped and rebuilt from the id, which is the only part of it
    that varies.
    """
    projects.sort(key=lambda p: int(p["id"]))
    tables: dict[str, list[str]] = {"regions": [], "comunas": [], "statuses": [], "typologies": []}
    index: dict[str, dict[str, int]] = {name: {} for name in tables}

    def intern(table: str, value: str) -> int:
        seen = index[table]
        if value not in seen:
            seen[value] = len(tables[table])
            tables[table].append(value)
        return seen[value]

    rows = [
        [
            int(p["id"]),
            p["name"],
            intern("regions", p["region"]),
            intern("comunas", p["comuna"]),
            intern("statuses", p["status"]),
            intern("typologies", p["typology"]),
            1 if p["instrument"] == "EIA" else 0,
            _year(p["filed"]),
            round(p["position"][0], 5),
            round(p["position"][1], 5),
            p["investmentMMUSD"],
        ]
        for p in projects
    ]

    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "seia-projects.json").write_text(
        json.dumps({"columns": COLUMNS, **tables, "projects": rows}, ensure_ascii=False, separators=(",", ":")),
        encoding="utf-8",
    )
    manifest = {
        "source": "Servicio de Evaluación Ambiental (SEA), e-SEIA public project search",
        "endpoints": [ROWS_JSON, KMZ],
        "captured": datetime.now(tz=UTC).date().isoformat(),
        "regions": regions,
        "count": len(rows),
        "columns": COLUMNS,
        "personalData": (
            "none: the proponent (TITULAR) and case officer (ENCARGADO) are dropped at capture, "
            "because they can name a natural person and this repository is public"
        ),
        "terms": (
            "e-SEIA is 'gratuito y público' (terms clauses 7-8). The terms do not mention "
            "automated access; this capture is rate-limited, cached and identifies itself."
        ),
        "note": "Only georeferenced projects are included; the rest have no point to draw.",
    }
    path = out_dir / "seia-projects.manifest.json"
    path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return path


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0] if __doc__ else None)
    parser.add_argument("--region", action="append", help="region code; repeatable, default all")
    args = parser.parse_args(argv)
    regions = args.region or REGION_CODES

    session = Session()
    projects: list[Project] = []
    try:
        for region in regions:
            projects.extend(fetch_region(session, region))
    except FetchError as exc:
        print(f"seia: {exc}", file=sys.stderr)
        return 1

    path = write_dataset(projects, regions)
    print(f"seia: {len(projects)} georeferenced projects -> {path.parent}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
