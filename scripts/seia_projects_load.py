"""Load the SEIA project inventory CSV into the shared kernel (HIF-37, task project-matching, ADR-0023).

The loader upserts a ``Project`` (keyed ``seia:<ID_EXPEDIENTE>``) and an ``Expediente`` per row and
drops personal data: the TITULAR and USUARIO columns are never written, even though the kernel's
``Expediente`` has columns for a titular (ADR-0020) -- matching does not need one (ADR-0024's
minimisation carried over). The qualification-date sentinel (1900-01-01 / -2208988800000) loads as
NULL.
"""

import csv
import hashlib
from datetime import date
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import cast

from geoalchemy2 import WKBElement
from sqlalchemy import func, select
from sqlalchemy.orm import Session
from sqlmodel import col

from hif_db.models import Expediente, Project
from hif_db.repositories.project import ExpedienteRepository, ProjectRepository

_QUALIFICATION_SENTINEL = date(1900, 1, 1)


def _parse_date(value: str) -> date | None:
    value = value.strip()
    if not value:
        return None
    parsed = date.fromisoformat(value)
    if parsed == _QUALIFICATION_SENTINEL:
        return None
    return parsed


def _parse_decimal(value: str) -> Decimal | None:
    value = value.strip()
    if not value:
        return None
    try:
        return Decimal(value)
    except InvalidOperation:
        return None


def _parse_float(value: str) -> float | None:
    value = value.strip()
    if not value:
        return None
    try:
        return float(value)
    except ValueError:
        return None


def _content_sha256(*parts: object) -> str:
    return hashlib.sha256(repr(parts).encode()).hexdigest()


def load_projects(session: Session, csv_path: Path) -> int:
    """Upsert the inventory rows of ``csv_path`` into the kernel; returns the number of expediente
    rows present for this CSV's ids after the run (stable across repeated runs, never duplicated)."""
    with csv_path.open(encoding="utf-8", newline="") as handle:
        reader = csv.DictReader(handle)
        rows = list(reader)

    seia_ids = [int(row["ID_EXPEDIENTE"].strip()) for row in rows]
    projects = [
        Project(key=f"seia:{seia_id}", name=row["NOMBRE_PROYECTO"].strip())
        for seia_id, row in zip(seia_ids, rows, strict=True)
    ]

    project_repo = ProjectRepository(session)
    project_repo.upsert_many(projects)
    project_ids = {
        project.key: project.id
        for project in session.scalars(select(Project).where(col(Project.key).in_(p.key for p in projects)))
    }

    expedientes: list[Expediente] = []
    for seia_id, row in zip(seia_ids, rows, strict=True):
        nombre = row["NOMBRE_PROYECTO"].strip()
        via = row["VIA_EVALUACION"].strip() or None
        letra_tipologia = row["LETRA_TIPOLOGIA"].strip() or None
        region = row["REGION"].strip() or None
        comunas = row["COMUNAS"].strip() or None
        estado = row["ESTADO_EVALUACION"].strip() or None
        fecha_presentacion = _parse_date(row["FECHA_PRESENTACION_ISO"])
        fecha_calificacion = _parse_date(row["FECHA_CALIFICACION_ISO"])
        inversion_us = _parse_decimal(row["INVERSION_US"])
        lon = _parse_float(row["LON"])
        lat = _parse_float(row["LAT"])
        url = row["URL_EXPEDIENTE"].strip() or None

        if lon is not None and lat is not None:
            location: str | None = f"SRID=4326;POINT({lon} {lat})"
            location_quality = "surveyed"
        else:
            location = None
            location_quality = "missing"

        content_sha256 = _content_sha256(
            seia_id,
            nombre,
            via,
            letra_tipologia,
            region,
            comunas,
            estado,
            fecha_presentacion,
            fecha_calificacion,
            inversion_us,
            url,
            location,
            location_quality,
        )

        expedientes.append(
            Expediente(
                project_id=project_ids[f"seia:{seia_id}"],
                seia_id=seia_id,
                name=nombre,
                instrument=via,
                typology_letter=letra_tipologia,
                region_label=region,
                comunas_text=comunas,
                listing_status=estado,
                filed_on=fecha_presentacion,
                qualified_on=fecha_calificacion,
                investment_usd=inversion_us,
                url=url,
                # SQLAlchemy/GeoAlchemy2 accept this EWKT text at flush time and convert it themselves.
                location=cast("WKBElement | None", location),
                location_quality=location_quality,
                content_sha256=content_sha256,
            )
        )

    expediente_repo = ExpedienteRepository(session)
    expediente_repo.upsert_many(expedientes)
    count_stmt = select(func.count()).select_from(Expediente).where(col(Expediente.seia_id).in_(seia_ids))
    return session.scalar(count_stmt) or 0
