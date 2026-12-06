"""Organisations (design §5.3): agencies, SEA offices, courts, companies, with every spelling as an alias.

No natural person is ever an organisation row. An organisation has no kernel actor: the actor depends
on the role it plays in a step, so it is recorded on the case event (design §5.5).
"""

from typing import Any

from sqlalchemy import CheckConstraint, SmallInteger, UniqueConstraint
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

ORGANIZATION_KINDS = (
    "sea_office",
    "sea_commission",
    "agency",
    "municipality",
    "regional_government",
    "court",
    "ministry",
    "company",
    "civil_society",
    "other",
)


class Organization(Timestamped, table=True):
    __tablename__ = "organization"
    __table_args__ = (
        UniqueConstraint("slug"),
        UniqueConstraint("rut"),
        one_of("kind", ORGANIZATION_KINDS, "kind"),
        CheckConstraint("rut ~ '^[0-9]{7,8}-[0-9K]$'", name="rut_format"),
    )

    id: int = id_field()  # set by the database at flush; never read before
    slug: str = Field(max_length=100)
    name: str
    kind: str = Field(max_length=30)
    rut: str | None = Field(default=None, max_length=10, description="Legal persons only, e.g. 76123456-K.")
    region_code: int | None = fk_field("region.code", nullable=True, sa_type=SmallInteger)
    parent_id: int | None = fk_field("organization.id", nullable=True)
    attributes: dict[str, Any] = jsonb_field()
    content_sha256: str | None = content_hash_field()
    import_run_id: int | None = import_run_field()


class OrganizationAlias(Timestamped, table=True):
    """Another name for an organisation in one naming scheme (gold body codes, e-SEIA sender strings...)."""

    __tablename__ = "organization_alias"
    __table_args__ = (UniqueConstraint("scheme", "alias"),)

    id: int = id_field()  # set by the database at flush; never read before
    organization_id: int = fk_field("organization.id")
    scheme: str = Field(max_length=40)
    alias: str
