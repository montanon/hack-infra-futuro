"""ORM models (ADR-0020): SQLModel tables, one module per scope, all on ``SQLModel.metadata``.

Every schema change ships with an Alembic migration (``make migration m="..."``). Importing this package
registers every table, which ``migrations/env.py`` relies on. The starter ``Item`` stays on its own
declarative ``Base`` until it is retired.
"""

from hif_db.models import _base  # noqa: F401  # sets the naming convention before any table exists
from hif_db.models.case import CaseEvent, SeiaCase
from hif_db.models.document import Document, DocumentFile, DocumentRecipient, DocumentType, Party
from hif_db.models.geodata import GeoFeature, GeoFeaturePart, GeoLayer, ProjectPart
from hif_db.models.items import Base, Item
from hif_db.models.parties import Organization, OrganizationAlias
from hif_db.models.project import Expediente, ExpedienteComuna, ExpedienteLink, Project, Typology
from hif_db.models.provenance import DataSource, ImportRun, SourceRecord, SourceRecordEntity
from hif_db.models.territory import Comuna, ComunaAlias, Holiday, Region

__all__ = [
    "Base",
    "CaseEvent",
    "Comuna",
    "ComunaAlias",
    "DataSource",
    "Document",
    "DocumentFile",
    "DocumentRecipient",
    "DocumentType",
    "Expediente",
    "ExpedienteComuna",
    "ExpedienteLink",
    "GeoFeature",
    "GeoFeaturePart",
    "GeoLayer",
    "Holiday",
    "ImportRun",
    "Item",
    "Organization",
    "OrganizationAlias",
    "Party",
    "Project",
    "ProjectPart",
    "Region",
    "SeiaCase",
    "SourceRecord",
    "SourceRecordEntity",
    "Typology",
]
