"""Curated reference data for e-SEIA document indexes (``data/seed/reference/``), kept by the team:

- ``document_types.csv``: each e-SEIA document label, exact, with its slug and category (design §5.6);
- ``organizations.csv``: each agency or company that sends or receives documents, by the exact name e-SEIA
  gives it, with its kind and its role in the actors register (``.agents/skills/corpus/seia/actors.md``).

No natural person is ever listed: an index name that is not here is a person, and the expediente importer
loads it unnamed (``hif_db.importers.seia_expediente``).
"""

import csv
from collections.abc import Iterator, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Final

from sqlalchemy import select
from sqlalchemy.orm import Session
from sqlmodel import SQLModel, col

from hif_db.importers._hash import content_sha256
from hif_db.importing import Derived, SourceRecord
from hif_db.models import DataSource, DocumentType, Organization, OrganizationAlias
from hif_db.repositories import DocumentTypeRepository, OrganizationAliasRepository, OrganizationRepository

SOURCE: Final = DataSource(
    slug="hif-seia-reference",
    title="e-SEIA document types and organisations (curated)",
    kind="file",
    publisher="Hack Infra Futuro team",
    personal_data_note="None: public agencies and companies only; natural persons are never listed.",
)
ALIAS_SCHEME: Final = "eseia-name"  # an organisation's name as e-SEIA's document index spells it
DOCUMENT_TYPE_TABLES: Final = (DocumentTypeRepository,)
ORGANIZATION_TABLES: Final = (OrganizationRepository, OrganizationAliasRepository)


@dataclass(frozen=True)
class OrganizationRef:
    slug: str
    role: str


def read_organizations(path: Path) -> dict[str, OrganizationRef]:
    """The curated organisations by their exact e-SEIA name."""
    with path.open(encoding="utf-8", newline="") as f:
        return {row["eseia_name"]: OrganizationRef(row["slug"], row["role"]) for row in csv.DictReader(f)}


@dataclass(frozen=True)
class DocumentTypeAdapter:
    path: Path
    data_source_slug: str = SOURCE.slug
    version: str = "1"

    def records(self) -> Iterator[SourceRecord]:
        with self.path.open(encoding="utf-8", newline="") as f:
            for row in csv.DictReader(f):
                kind = DocumentType(slug=row["slug"], name=row["name"], category=row["category"])
                yield SourceRecord(f"type/{row['slug']}", dict(row), (kind,))


@dataclass(frozen=True)
class OrganizationAdapter:
    path: Path
    data_source_slug: str = SOURCE.slug
    version: str = "1"

    def records(self) -> Iterator[SourceRecord]:
        with self.path.open(encoding="utf-8", newline="") as f:
            for row in csv.DictReader(f):
                org = Organization(slug=row["slug"], name=row["eseia_name"], kind=row["kind"])
                org.content_sha256 = content_sha256(
                    self.version, {"slug": org.slug, "name": org.name, "kind": org.kind}
                )
                yield SourceRecord(f"org/{row['slug']}", dict(row), (org,))

    def derive(self, table: type[SQLModel], records: Sequence[SourceRecord], session: Session) -> Derived:
        """Each organisation's e-SEIA name as an alias, once the organisations of the batch are written."""
        if table is not OrganizationAlias:
            return Derived(())
        slugs = [r.payload["slug"] for r in records]
        ids = dict(
            session.execute(
                select(col(Organization.slug), col(Organization.id)).where(col(Organization.slug).in_(slugs))
            ).all()
        )
        aliases = [
            OrganizationAlias(
                organization_id=ids[r.payload["slug"]], scheme=ALIAS_SCHEME, alias=r.payload["eseia_name"]
            )
            for r in records
        ]
        return Derived(aliases, origins=[r.source_ref for r in records])
