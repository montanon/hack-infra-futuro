"""ORM models (ADR-0020): SQLModel tables, one module per scope, all on ``SQLModel.metadata``.

Every schema change ships with an Alembic migration (``make migration m="..."``). Importing this package
registers every table, which ``migrations/env.py`` relies on. The starter ``Item`` stays on its own
declarative ``Base`` until it is retired.
"""

from hif_db.models import _base  # noqa: F401  # sets the naming convention before any table exists
from hif_db.models.benchmark import (
    BenchmarkCase,
    Checker,
    CheckerRun,
    CheckerRunAttempt,
    CheckerRunInput,
    Finding,
    FindingMatch,
    GoldItem,
    GoldLink,
    GoldSet,
    ModelResponse,
    RunScore,
)
from hif_db.models.blob import BLOB_CONTENT_TYPES, Blob
from hif_db.models.case import CaseEvent, SeiaCase
from hif_db.models.document import Document, DocumentFile, DocumentRecipient, DocumentType, Party
from hif_db.models.document_text import ParsedPage, ParseRun, TextChunk
from hif_db.models.evaluation import (
    Adenda,
    ExpedientePermit,
    Icsara,
    Observation,
    ObservationAttribution,
    Pas,
    PasGrantor,
    Pronouncement,
    PronouncementPas,
)
from hif_db.models.expediente_fetch import FETCH_STATUSES, INDEX_PROCEEDING_REF, ExpedienteFetch
from hif_db.models.geodata import GeoFeature, GeoFeaturePart, GeoLayer, ProjectPart
from hif_db.models.icsara_answer import IcsaraAnswer
from hif_db.models.items import Base, Item
from hif_db.models.notification import (
    AppUser,
    CaseAssignment,
    CaseFollower,
    Notification,
    NotificationDelivery,
    OrganizationMember,
)
from hif_db.models.parties import Organization, OrganizationAlias
from hif_db.models.proceedings import (
    CitizenObservation,
    ParticipationProcess,
    Proceeding,
    ProceedingDocument,
    Qualification,
    RcaCommitment,
)
from hif_db.models.project import Expediente, ExpedienteComuna, ExpedienteLink, Project, Typology
from hif_db.models.provenance import DataSource, ImportRun, SourceRecord, SourceRecordEntity
from hif_db.models.territory import Comuna, ComunaAlias, Holiday, Provincia, Region

__all__ = [
    "BLOB_CONTENT_TYPES",
    "FETCH_STATUSES",
    "INDEX_PROCEEDING_REF",
    "Adenda",
    "AppUser",
    "Base",
    "BenchmarkCase",
    "Blob",
    "CaseAssignment",
    "CaseEvent",
    "CaseFollower",
    "Checker",
    "CheckerRun",
    "CheckerRunAttempt",
    "CheckerRunInput",
    "CitizenObservation",
    "Comuna",
    "ComunaAlias",
    "DataSource",
    "Document",
    "DocumentFile",
    "DocumentRecipient",
    "DocumentType",
    "Expediente",
    "ExpedienteComuna",
    "ExpedienteFetch",
    "ExpedienteLink",
    "ExpedientePermit",
    "Finding",
    "FindingMatch",
    "GeoFeature",
    "GeoFeaturePart",
    "GeoLayer",
    "GoldItem",
    "GoldLink",
    "GoldSet",
    "Holiday",
    "Icsara",
    "IcsaraAnswer",
    "ImportRun",
    "Item",
    "ModelResponse",
    "Notification",
    "NotificationDelivery",
    "Observation",
    "ObservationAttribution",
    "Organization",
    "OrganizationAlias",
    "OrganizationMember",
    "ParseRun",
    "ParsedPage",
    "ParticipationProcess",
    "Party",
    "Pas",
    "PasGrantor",
    "Proceeding",
    "ProceedingDocument",
    "Project",
    "ProjectPart",
    "Pronouncement",
    "PronouncementPas",
    "Provincia",
    "Qualification",
    "RcaCommitment",
    "Region",
    "RunScore",
    "SeiaCase",
    "SourceRecord",
    "SourceRecordEntity",
    "TextChunk",
    "Typology",
]
