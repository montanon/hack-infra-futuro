"""S1 (HIF-60): "expedientes within N metres" uses the GiST index on the geography column and skips
placeholder points; every named CHECK exists in the database (autogenerate does not compare CHECKs)."""

from sqlalchemy import insert, select
from sqlalchemy.orm import Session
from sqlmodel import col

from hif_db.models import Expediente, Project

NEAR_QUERY = (
    "SELECT id FROM expediente WHERE location_quality = 'surveyed' "
    "AND ST_DWithin(location, ST_GeogFromText(%(pt)s), %(radius)s) "
    "ORDER BY location <-> ST_GeogFromText(%(pt)s), id LIMIT 10"
)
SANTIAGO = "SRID=4326;POINT(-70.6506 -33.4372)"


def _seed(session: Session, n: int = 4000) -> Project:
    project = Project(key="seia:900001", name="Synthetic")
    session.add(project)
    session.flush()
    # A deterministic scatter over mainland Chile's bounding box: about 8 x 37 degrees.
    rows = [
        {
            "project_id": project.id,
            "seia_id": 10_000 + i,
            "name": f"Synthetic {i}",
            "location": f"SRID=4326;POINT({-75 + (i * 7919 % 8000) / 1000:.6f} {-55 + (i * 104729 % 37000) / 1000:.6f})",
            "location_quality": "surveyed",
        }
        for i in range(n)
    ]
    session.execute(insert(Expediente), rows)
    return project


def _near(session: Session, radius_m: float, pt: str = SANTIAGO) -> list[int]:
    return [row[0] for row in session.connection().exec_driver_sql(NEAR_QUERY, {"pt": pt, "radius": radius_m})]


def test_near_a_point_uses_the_gist_index(session: Session) -> None:
    _seed(session)
    session.connection().exec_driver_sql("ANALYZE expediente")
    # The index must be usable for this predicate; forbidding seq scans keeps the test off cost estimates.
    session.connection().exec_driver_sql("SET LOCAL enable_seqscan = off")
    plan = "\n".join(
        row[0]
        for row in session.connection().exec_driver_sql("EXPLAIN " + NEAR_QUERY, {"pt": SANTIAGO, "radius": 2000})
    )
    assert "ix_expediente_location" in plan, plan


def test_near_a_point_orders_by_distance_and_skips_placeholders(session: Session) -> None:
    project = Project(key="seia:900002", name="Synthetic")
    session.add(project)
    session.flush()
    session.execute(
        insert(Expediente),
        [
            # about 1.1 km and 0.11 km north of the point, then a placeholder right on it
            {
                "project_id": project.id,
                "seia_id": 1,
                "name": "far",
                "location": "SRID=4326;POINT(-70.6506 -33.4272)",
                "location_quality": "surveyed",
            },
            {
                "project_id": project.id,
                "seia_id": 2,
                "name": "near",
                "location": "SRID=4326;POINT(-70.6506 -33.4362)",
                "location_quality": "surveyed",
            },
            {
                "project_id": project.id,
                "seia_id": 3,
                "name": "placeholder",
                "location": SANTIAGO,
                "location_quality": "placeholder",
            },
            {
                "project_id": project.id,
                "seia_id": 4,
                "name": "outside",
                "location": "SRID=4326;POINT(-70.0 -33.0)",
                "location_quality": "surveyed",
            },
        ],
    )
    ids = _near(session, radius_m=2000)
    names = dict(session.execute(select(col(Expediente.id), col(Expediente.name))).all())
    assert [names[i] for i in ids] == ["near", "far"]


def test_every_named_check_exists_in_the_database(session: Session) -> None:
    from sqlmodel import SQLModel

    expected = {
        str(c.name)
        for table in SQLModel.metadata.tables.values()
        for c in table.constraints
        if c.__class__.__name__ == "CheckConstraint"
    }
    present = {
        row[0] for row in session.connection().exec_driver_sql("SELECT conname FROM pg_constraint WHERE contype = 'c'")
    }
    assert expected
    assert expected <= present, sorted(expected - present)
