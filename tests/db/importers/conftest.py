"""Importer tests run real, committing imports against the migrated schema, so each test starts and
ends with the imported tables empty."""

from collections.abc import Iterator

import pytest
from sqlalchemy import delete
from sqlalchemy.engine import Engine

from hif_db.models import (
    Comuna,
    ComunaAlias,
    DataSource,
    Document,
    DocumentFile,
    DocumentRecipient,
    DocumentType,
    Expediente,
    ExpedienteComuna,
    ImportRun,
    Organization,
    OrganizationAlias,
    Party,
    Project,
    Provincia,
    Region,
    SourceRecord,
    SourceRecordEntity,
)
from hif_db.service import DatabaseService

# Children first, so no foreign key stops a delete.
IMPORTED = (
    DocumentFile,
    DocumentRecipient,
    Document,
    Party,
    DocumentType,
    OrganizationAlias,
    Organization,
    ExpedienteComuna,
    Expediente,
    Project,
    ComunaAlias,
    Comuna,
    Provincia,
    Region,
    SourceRecordEntity,
    SourceRecord,
    ImportRun,
    DataSource,
)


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
