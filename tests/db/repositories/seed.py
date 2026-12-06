"""Synthetic S1 rows for repository tests: two regions, three comunas with square outlines, projects and
expedientes. No real person's name anywhere (design §4); place names are public geography."""

import hashlib
from datetime import date
from typing import Any

from sqlalchemy.orm import Session

from hif_db.models import Comuna, DataSource, Expediente, ImportRun, Project, Region


def sha(*parts: object) -> str:
    return hashlib.sha256(repr(parts).encode()).hexdigest()


def square(lon: float, lat: float, half: float = 0.05) -> Any:
    """A square MULTIPOLYGON centred on (lon, lat), as EWKT (GeoAlchemy2 accepts it for a geometry column)."""
    w, e, s, n = lon - half, lon + half, lat - half, lat + half
    return f"SRID=4326;MULTIPOLYGON((({w} {s},{e} {s},{e} {n},{w} {n},{w} {s})))"


# Each comuna: its code, region, name, normalised name and the centre of its square outline.
COMUNAS = [
    ("13101", 13, "Santiago", "santiago", (-70.65, -33.45)),
    ("13114", 13, "Las Condes", "las condes", (-70.55, -33.40)),
    ("05101", 5, "Valparaíso", "valparaiso", (-71.62, -33.05)),
]


def seed_territory(session: Session) -> None:
    session.add_all(
        [
            Region(code=13, name="Metropolitana de Santiago", roman="RM", content_sha256=sha("13")),
            Region(code=5, name="Valparaíso", roman="V", content_sha256=sha("5")),
        ]
    )
    session.flush()
    for cut, region, name, key, (lon, lat) in COMUNAS:
        session.add(
            Comuna(cut=cut, region_code=region, name=name, name_key=key, geom=square(lon, lat), content_sha256=sha(cut))
        )
    session.flush()


def seed_run(session: Session, slug: str = "test-source") -> ImportRun:
    source = DataSource(slug=slug, title="A test source", kind="file")
    session.add(source)
    session.flush()
    run = ImportRun(data_source_id=source.id, adapter_version="1")  # type: ignore[arg-type]  # set by the flush
    session.add(run)
    session.flush()
    return run


def expediente(seia_id: int, project: Project, **fields: Any) -> Expediente:
    values: dict[str, Any] = {
        "seia_id": seia_id,
        "project_id": project.id,
        "name": f"Proyecto {seia_id}",
        "instrument": "DIA",
        "listing_status": "Aprobado",
        "filed_on": date(2024, 1, 1),
        "location_quality": "missing",
    }
    values.update(fields)
    values.setdefault("content_sha256", sha(seia_id, sorted(values.items(), key=lambda kv: kv[0])))
    return Expediente(**values)


def project(session: Session, key: str) -> Project:
    p = Project(key=key, name=key)
    session.add(p)
    session.flush()
    return p
