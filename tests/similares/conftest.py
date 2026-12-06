"""Synthetic-expediente factory for the similares tests. No real names, ever.

The similares tests keep their original vocabulary (``id_expediente``, ``letra_tipologia``,
``comunas``, ``region``, ``estado``, ``lon``/``lat``); the factory maps it onto the shared kernel
(ADR-0020): one ``Project`` keyed ``seia:<id>`` and one ``Expediente`` carrying the fields matching
reads. ``titular_name`` is never set: matching does not need it (ADR-0024's minimisation carried
over to the kernel).
"""

from __future__ import annotations

import itertools
from collections.abc import Callable
from datetime import date
from decimal import Decimal
from typing import TYPE_CHECKING, Any

import pytest
from sqlalchemy.orm import Session

if TYPE_CHECKING:
    from hif_db.models import Expediente

# similares vocabulary -> kernel columns
_MAPPING = {
    "via": "instrument",
    "letra_tipologia": "typology_letter",
    "region": "region_label",
    "comunas": "comunas_text",
    "estado": "listing_status",
    "fecha_presentacion": "filed_on",
    "fecha_calificacion": "qualified_on",
    "inversion_us": "investment_usd",
}


@pytest.fixture
def make_project(session: Session) -> Callable[..., Expediente]:
    counter = itertools.count(9000000001)

    def _make(**overrides: object) -> Expediente:
        from hif_db.models import Expediente, Project

        auto_id = next(counter)  # consumed on every call, so explicit ids never collide with auto ones
        raw_id = overrides.pop("id_expediente", None)
        seia_id = int(str(raw_id)) if raw_id is not None else auto_id
        lon = overrides.pop("lon", -70.66)
        lat = overrides.pop("lat", -33.44)
        project = Project(key=f"seia:{seia_id}", name="Proyecto Sintético")
        session.add(project)
        session.flush()
        values: dict[str, Any] = {
            "seia_id": seia_id,
            "project_id": project.id,
            "name": "Proyecto Sintético",
            "instrument": "DIA",
            "typology_letter": "x.1",
            "region_label": "XIII",
            "comunas_text": "Pudahuel",
            "listing_status": "Aprobado",
            "filed_on": date(2023, 1, 15),
            "qualified_on": date(2023, 9, 1),
            "investment_usd": Decimal(1000000),
            "url": "https://example.invalid/expediente",
            "location_quality": "surveyed",
            "location": f"SRID=4326;POINT({lon} {lat})",
        }
        for key, value in overrides.items():
            values[_MAPPING.get(key, key)] = value
        expediente = Expediente(**values)
        session.add(expediente)
        session.flush()
        return expediente

    return _make
