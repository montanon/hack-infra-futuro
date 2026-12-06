"""Data access, one repository per table on ``BaseRepository``. Repositories take a session and return
ORM objects; they never commit (the caller's ``DatabaseService.transaction()`` does) and hold no HTTP types.

The starter ``items`` functions stay importable from here until the items example is dropped.
"""

from hif_db.repositories.blob import BlobRepository
from hif_db.repositories.document_text import ChunkRow, PageRow, ParseRunRepository, TextSearch
from hif_db.repositories.documents import (
    DocumentFileRepository,
    DocumentRecipientRepository,
    DocumentRepository,
    DocumentTypeRepository,
    DocumentWithFiles,
    PartyRepository,
)
from hif_db.repositories.expediente_fetch import ExpedienteFetchRepository
from hif_db.repositories.geodata import GeoFeatureRepository, GeoLayerRepository, NearbyFeature, ProjectPartRepository
from hif_db.repositories.items import add_item, list_items
from hif_db.repositories.notifications import (
    AppUserRepository,
    CaseAssignmentRepository,
    CaseAudienceQueries,
    CaseFollowerRepository,
    CaseMember,
    NotificationDeliveryRepository,
    NotificationRepository,
    OrganizationMemberRepository,
)
from hif_db.repositories.parties import OrganizationAliasRepository, OrganizationRepository
from hif_db.repositories.project import (
    ExpedienteComunaRepository,
    ExpedienteFilter,
    ExpedienteLinkRepository,
    ExpedienteRepository,
    ProjectRepository,
    TypologyRepository,
)
from hif_db.repositories.project_groups import Located, MapPoint, NearbyProject, ProjectGroup, ProjectGroupQueries
from hif_db.repositories.provenance import (
    DataSourceRepository,
    ImportRunRepository,
    SourceRecordEntityRepository,
    SourceRecordRepository,
)
from hif_db.repositories.territory import (
    ComunaAliasRepository,
    ComunaRepository,
    HolidayRepository,
    ProvinciaRepository,
    RegionRepository,
)

__all__ = [
    "AppUserRepository",
    "BlobRepository",
    "CaseAssignmentRepository",
    "CaseAudienceQueries",
    "CaseFollowerRepository",
    "CaseMember",
    "ChunkRow",
    "ComunaAliasRepository",
    "ComunaRepository",
    "DataSourceRepository",
    "DocumentFileRepository",
    "DocumentRecipientRepository",
    "DocumentRepository",
    "DocumentTypeRepository",
    "DocumentWithFiles",
    "ExpedienteComunaRepository",
    "ExpedienteFetchRepository",
    "ExpedienteFilter",
    "ExpedienteLinkRepository",
    "ExpedienteRepository",
    "GeoFeatureRepository",
    "GeoLayerRepository",
    "HolidayRepository",
    "ImportRunRepository",
    "Located",
    "MapPoint",
    "NearbyFeature",
    "NearbyProject",
    "NotificationDeliveryRepository",
    "NotificationRepository",
    "OrganizationAliasRepository",
    "OrganizationMemberRepository",
    "OrganizationRepository",
    "PageRow",
    "ParseRunRepository",
    "PartyRepository",
    "ProjectGroup",
    "ProjectGroupQueries",
    "ProjectPartRepository",
    "ProjectRepository",
    "ProvinciaRepository",
    "RegionRepository",
    "SourceRecordEntityRepository",
    "SourceRecordRepository",
    "TextSearch",
    "TypologyRepository",
    "add_item",
    "list_items",
]
