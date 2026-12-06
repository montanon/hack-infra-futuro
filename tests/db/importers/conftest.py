"""Importer tests run real, committing imports against the migrated schema, so each test starts and
ends with the imported tables empty."""

from collections.abc import Iterator

import pytest
from sqlalchemy import delete
from sqlalchemy.engine import Engine

from hif_db.models import Comuna, DataSource, Expediente, ExpedienteComuna, Project, Region
from hif_db.service import DatabaseService

# Children first, so no foreign key stops a delete.
IMPORTED = (ExpedienteComuna, Expediente, Project, Comuna, Region, DataSource)


def _empty(engine: Engine) -> None:
    with engine.begin() as connection:
        for model in IMPORTED:
            connection.execute(delete(model))


@pytest.fixture
def db(engine: Engine) -> Iterator[DatabaseService]:
    _empty(engine)
    try:
        yield DatabaseService(engine=engine)
    finally:
        _empty(engine)
