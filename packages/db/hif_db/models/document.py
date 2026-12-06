"""Documents, the parties that send and receive them, and their files (design §5.6).

An expediente's document index is its event log: rows the importers copy from e-SEIA, never edited by the
kernel. A document or a party belongs to exactly one owner, an expediente or (for a proceeding with no
expediente, such as a pertinencia) a project, so no copy of a project id can go stale when expedientes
are merged into one project. Natural persons are never named: a party holds a role, an ``appearance_ref``
(where it first appears, plus an ordinal) and a non-identifying label.

The schema does not check that a document's sender, recipients and parent share its owner: the importer
builds all of them from one expediente's index, and its tests check that. "Everything of a project" reads
``project_id = :p OR expediente_id IN (the project's expedientes)``, following merges one hop. A file's
name as filed is stored in ``document_file.original_name`` (project data is public: ADR-0024); its content is a ``blob``.
"""

from datetime import datetime
from typing import Any

from sqlalchemy import BigInteger, CheckConstraint, DateTime, Index, SmallInteger, UniqueConstraint
from sqlalchemy.sql.elements import conv
from sqlmodel import Field

from hif_db.models._base import (
    Timestamped,
    content_hash_field,
    fk_field,
    id_field,
    import_run_field,
    jsonb_field,
    one_of,
)

DOCUMENT_CATEGORIES = (
    "filing",
    "request",
    "publicity",
    "pronouncement",
    "icsara",
    "adenda",
    "clock",
    "pac",
    "field_visit",
    "committee",
    "decision",
    "rca",
    "recurso",
    "judicial",
    "notice",
    "other",
)
INDEX_PARTS = ("evaluacion", "recursos", "pac", "judicial")
PARTY_KINDS = ("organization", "natural_person", "group")
FILE_STORAGES = ("data-seia", "seed", "object-store", "seia-url", "archive")
ONE_OWNER = "num_nonnulls(expediente_id, project_id) = 1"


class DocumentType(Timestamped, table=True):
    """An e-SEIA document label, exact (``Extracto``, ``Estudio de impacto ambiental``), and its category."""

    __tablename__ = "document_type"
    __table_args__ = (
        UniqueConstraint("slug"),
        UniqueConstraint("name"),
        one_of("category", DOCUMENT_CATEGORIES, "category"),
    )

    id: int = id_field()  # set by the database at flush; never read before
    slug: str = Field(max_length=100)
    name: str
    category: str = Field(max_length=20)


class Party(Timestamped, table=True):
    """Someone who acts in an expediente or proceeding, by role. Organisations link to ``organization``;
    a natural person or a group of them is keyed by where it appears, never by name."""

    __tablename__ = "party"
    __table_args__ = (
        UniqueConstraint(
            "expediente_id",
            "project_id",
            "role",
            "organization_id",
            "appearance_ref",
            name=conv("uq_party_natural_key"),  # the generated name passes Postgres's 63 characters
            postgresql_nulls_not_distinct=True,
        ),
        CheckConstraint(ONE_OWNER, name="one_owner"),
        one_of("kind", PARTY_KINDS, "kind"),
        CheckConstraint("(organization_id IS NOT NULL) = (kind = 'organization')", name="organization_iff_kind"),
        CheckConstraint("(appearance_ref IS NULL) = (kind = 'organization')", name="appearance_iff_person"),
        CheckConstraint("member_count IS NULL OR (kind = 'group' AND member_count >= 2)", name="member_count_group"),
    )

    id: int = id_field()  # set by the database at flush; never read before
    expediente_id: int | None = fk_field("expediente.id", nullable=True)
    project_id: int | None = fk_field("project.id", nullable=True)
    kind: str = Field(max_length=20)
    organization_id: int | None = fk_field("organization.id", nullable=True)
    role: str = Field(max_length=40)  # actors-register id: titular, observante-pac, interesado, ...
    appearance_ref: str | None = Field(default=None, max_length=200)  # "evaluacion/38#3"
    member_count: int | None = Field(default=None, sa_type=SmallInteger)
    label: str | None = None  # non-identifying: "PAC requester 3, row 38"
    content_sha256: str | None = content_hash_field()
    import_run_id: int | None = import_run_field()


class Document(Timestamped, table=True):
    """One row of an e-SEIA document index (or of a proceeding's file)."""

    __tablename__ = "document"
    __table_args__ = (
        UniqueConstraint("expediente_id", "project_id", "source_ref", postgresql_nulls_not_distinct=True),
        CheckConstraint(ONE_OWNER, name="one_owner"),
        one_of("part", INDEX_PARTS, "part"),
        CheckConstraint("tier IN (1, 2)", name="tier"),
        CheckConstraint("parent_document_id <> id", name="not_own_parent"),
        Index(None, "expediente_id", "part", "index_seia_id", "row_no"),
    )

    id: int = id_field()  # set by the database at flush; never read before
    expediente_id: int | None = fk_field("expediente.id", nullable=True)
    project_id: int | None = fk_field("project.id", nullable=True)
    source_ref: str = Field(max_length=300)  # evaluacion/40, recursos/2146311207/7, judicial/<file stem>
    index_seia_id: int | None = Field(default=None, sa_type=BigInteger)  # the e-SEIA index the row is listed in
    part: str | None = Field(default=None, max_length=20)
    row_no: int | None = None  # restarts per sub-index: never a key
    # 2024-13-105-40. Not unique: a resolution and its notification share one (seed expediente 2147933035).
    folio: str | None = Field(default=None, max_length=40, index=True)
    official_number: str | None = Field(default=None, max_length=80)
    document_type_id: int | None = fk_field("document_type.id", nullable=True)
    sender_party_id: int | None = fk_field("party.id", nullable=True)
    generated_at: datetime | None = Field(default=None, sa_type=DateTime(timezone=True), index=True)
    seia_document_id: int | None = Field(default=None, sa_type=BigInteger, index=True)  # repeats across rows
    parent_document_id: int | None = fk_field("document.id", nullable=True)
    tier: int | None = Field(default=None, sa_type=SmallInteger)  # 1 ground truth, 2 notices
    attributes: dict[str, Any] = jsonb_field()
    content_sha256: str | None = content_hash_field()
    import_run_id: int | None = import_run_field()


class DocumentRecipient(Timestamped, table=True):
    """One addressee of a document: "N destinatarios" lists become one row per party."""

    __tablename__ = "document_recipient"

    document_id: int = Field(foreign_key="document.id", ondelete="RESTRICT", primary_key=True, sa_type=BigInteger)
    party_id: int = Field(foreign_key="party.id", ondelete="RESTRICT", primary_key=True, sa_type=BigInteger, index=True)


class DocumentFile(Timestamped, table=True):
    """One file of an index row. ``locator`` is the scorer's name for it (``dia-cap1``, ``adenda1``)."""

    __tablename__ = "document_file"
    __table_args__ = (
        UniqueConstraint("storage", "path"),
        UniqueConstraint("document_id", "locator"),
        one_of("storage", FILE_STORAGES, "storage"),
        CheckConstraint("sha256 IS NULL OR sha256 ~ '^[0-9a-f]{64}$'", name="sha256_hex"),
        CheckConstraint("bytes IS NULL OR bytes >= 0", name="bytes_non_negative"),
        UniqueConstraint("id", "blob_id"),  # the target of future composite foreign keys
        # An archive member (HIF-173): under its root archive's file, keyed on its member key.
        UniqueConstraint("parent_file_id", "member_key"),
        CheckConstraint("(storage = 'archive') = (parent_file_id IS NOT NULL)", name="archive_has_parent"),
        CheckConstraint("(parent_file_id IS NULL) = (member_key IS NULL)", name="member_key_iff_member"),
        CheckConstraint("(parent_file_id IS NULL) = (extracted_by_parse_run_id IS NULL)", name="member_has_extraction"),
        CheckConstraint("member_key IS NULL OR member_key ~ '^[0-9a-f]{64}$'", name="member_key_hex"),
    )

    id: int = id_field()  # set by the database at flush; never read before
    document_id: int = fk_field("document.id")
    storage: str = Field(max_length=20)
    path: str  # a repo-relative path, an object key, or the e-SEIA file URL when not downloaded
    locator: str | None = Field(default=None, max_length=60, index=True)
    sha256: str | None = Field(default=None, max_length=64, index=True)
    bytes: int | None = Field(default=None, sa_type=BigInteger)
    media_type: str | None = Field(default=None, max_length=100)
    blob_id: int | None = fk_field("blob.id", nullable=True)  # null while a seia-url file is not downloaded
    original_name: str | None = None  # the name as filed, NFC-normalised by the writer
    content_sha256: str | None = content_hash_field()
    import_run_id: int | None = import_run_field()
    # Archive members (HIF-173). ``member_key`` is sha256 of the member's path, a NUL and its content sha256:
    # one archive can list a path twice with different bytes. ``path`` is file:<parent>!<member_key>.
    parent_file_id: int | None = Field(
        default=None, foreign_key="document_file.id", ondelete="CASCADE", sa_type=BigInteger, nullable=True, index=True
    )
    member_key: str | None = Field(default=None, max_length=64)
    member_name: str | None = None  # the path in the archive as docparse lists it (NFC, / separators), for display
    extracted_by_parse_run_id: int | None = Field(
        default=None, foreign_key="parse_run.id", ondelete="RESTRICT", sa_type=BigInteger, nullable=True
    )
    retired_by_parse_run_id: int | None = Field(  # a later unpack no longer lists the member; never deleted
        default=None, foreign_key="parse_run.id", ondelete="RESTRICT", sa_type=BigInteger, nullable=True
    )
