"""Platform fixtures: an HTTP client wired to the per-test database session."""

from __future__ import annotations

from collections.abc import Iterator
from datetime import date
from decimal import Decimal
from itertools import count
from typing import TYPE_CHECKING, Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from hif_db.session import get_session
from platform_api.main import create_app

if TYPE_CHECKING:
    from collections.abc import Callable

    from hif_db.models import Expediente as SeiaProject


@pytest.fixture
def client(session: Session) -> Iterator[TestClient]:
    app = create_app()
    app.dependency_overrides[get_session] = lambda: session
    with TestClient(app) as c:
        yield c


# similares vocabulary -> kernel columns (mirrors tests/similares/conftest.py, ADR-0020)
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
def make_project(session: Session) -> Callable[..., SeiaProject]:
    """Synthetic SEIA project factory (mirrors tests/similares). No real names, ever."""
    counter = count(9000000001)

    def _make(**overrides: object) -> SeiaProject:
        from hif_db.models import Expediente, Project

        auto_id = next(counter)  # consumed on every call, so explicit ids never collide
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
