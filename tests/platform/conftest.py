"""Platform fixtures: an HTTP client wired to the per-test database session."""

from __future__ import annotations

from collections.abc import Iterator
from datetime import date
from decimal import Decimal
from itertools import count
from typing import TYPE_CHECKING

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from hif_db.session import get_session
from platform_api.main import create_app

if TYPE_CHECKING:
    from collections.abc import Callable

    from hif_db.models import SeiaProject


@pytest.fixture
def client(session: Session) -> Iterator[TestClient]:
    app = create_app()
    app.dependency_overrides[get_session] = lambda: session
    with TestClient(app) as c:
        yield c


@pytest.fixture
def make_project(session: Session) -> Callable[..., SeiaProject]:
    """Synthetic SEIA project factory (mirrors tests/similares). No real names, ever."""
    counter = count(9000000001)

    def _make(**overrides: object) -> SeiaProject:
        from hif_db.models import SeiaProject

        defaults: dict[str, object] = {
            "id_expediente": str(next(counter)),
            "nombre": "Proyecto Sintético",
            "via": "DIA",
            "letra_tipologia": "x.1",
            "region": "XIII",
            "comunas": "Pudahuel",
            "estado": "Aprobado",
            "fecha_presentacion": date(2023, 1, 15),
            "fecha_calificacion": date(2023, 9, 1),
            "inversion_us": Decimal(1000000),
            "lon": -70.66,
            "lat": -33.44,
            "locacion_sospechosa": False,
            "url": "https://example.invalid/expediente",
        }
        project = SeiaProject(**(defaults | overrides))
        session.add(project)
        session.flush()
        return project

    return _make
