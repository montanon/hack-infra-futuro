"""Projects and expedientes (design §5.4).

An **expediente** is what e-SEIA records under one ``id_expediente``: its titular, location, typology,
status as e-SEIA states it. Importers write it, never the kernel. A **project** is the undertaking one
or more expedientes evaluate (a modification re-enters, a withdrawn DIA is re-filed): a thin group,
folded into another (never repointed) when a link is found. Where a case *is* in the process lives in ``seia_case`` only (§5.5).
"""

from datetime import date
from decimal import Decimal
from typing import Any

from geoalchemy2 import Geography, WKBElement
from pydantic import ConfigDict
from sqlalchemy import (
    CHAR,
    BigInteger,
    Boolean,
    CheckConstraint,
    Column,
    Computed,
    ForeignKeyConstraint,
    Index,
    Numeric,
    UniqueConstraint,
)
from sqlalchemy.sql.elements import conv
from sqlmodel import Field

from hif_db.models._base import (
    SRID,
    Timestamped,
    content_hash_field,
    fk_field,
    id_field,
    import_run_field,
    jsonb_field,
    one_of,
)

# The e-SEIA project search's status list (corpus seia/systems-and-data.md, official, 2026-11-29).
LISTING_STATUSES = (
    "En Admisión",
    "En Calificación",
    "Aprobado",
    "Rechazado",
    "No Admitido a Tramitación",
    "No calificado",
    "Desistido",
    "Abandonado",
    "Caducado",
    "Revocado",
    "Renuncia RCA",
)
INSTRUMENTS = ("DIA", "EIA")
# ``offshore``: a point neither inside a comuna nor within 100 km of one (HIF-70's rule, HIF-144); kept as
# published, never drawn or used for distance.
LOCATION_QUALITIES = ("surveyed", "placeholder", "missing", "offshore")
# Why two expedientes are related. ``filed_as``: a platform draft and the e-SEIA expediente it became.
LINK_KINDS = ("modification_of", "refiling_of", "filed_as")
MERGE_BASES = (*LINK_KINDS, "curated")


class Project(Timestamped, table=True):
    """A group of expedientes about one undertaking. No source gives project identity, so the key is the
    record that founded it: ``seia:<seia_id>`` for the first expediente, ``<kind>:<source_ref>`` for a
    proceeding with no expediente (a pertinencia), ``draft:<uuid>`` for a platform draft.

    Nothing is ever repointed. When two projects turn out to be one, the absorbed one gets
    ``merged_into_id`` (the survivor: the project of the earliest-filed expediente) and the reason;
    readers follow that one hop, and merging into an absorbed project moves its absorbed ones too.

    One hop is enforced: ``merged_into_id`` may only name a root. ``is_root`` and ``merge_target_root``
    are generated, and a deferred composite foreign key ties ``(merged_into_id, merge_target_root)`` to a
    row whose ``(id, is_root)`` is ``(merged_into_id, true)``. A chain, or folding a project that still has
    members without moving them, fails at commit; ``ProjectWriter.fold`` moves them in the same transaction."""

    __tablename__ = "project"
    __table_args__ = (
        UniqueConstraint("key"),
        CheckConstraint("key ~ '^[a-z_]+:.+$'", name="key_format"),
        one_of("merge_basis", MERGE_BASES, "merge_basis"),
        CheckConstraint("(merged_into_id IS NULL) = (merge_basis IS NULL)", name="merge_basis_iff_merged"),
        CheckConstraint("merged_into_id <> id", name="not_merged_into_self"),
        UniqueConstraint("id", "is_root"),
        ForeignKeyConstraint(
            ["merged_into_id", "merge_target_root"],
            ["project.id", "project.is_root"],
            name=conv("fk_project_merged_into_a_root"),
            deferrable=True,
            initially="DEFERRED",
        ),
    )

    id: int = id_field()  # set by the database at flush; never read before
    key: str = Field(max_length=120)
    name: str
    merged_into_id: int | None = fk_field("project.id", nullable=True)
    merge_basis: str | None = Field(default=None, max_length=20)
    # Generated columns: the database always computes them, and the repository never sends them. The
    # default only lets an unsaved Project be built; a stored row always carries the computed value.
    is_root: bool = Field(  # generated: true unless folded
        default=None, sa_column=Column(Boolean, Computed("merged_into_id IS NULL", persisted=True), nullable=False)
    )
    merge_target_root: bool | None = Field(  # generated: true when folded, so the FK requires a root target
        default=None,
        sa_column=Column(Boolean, Computed("CASE WHEN merged_into_id IS NOT NULL THEN true END", persisted=True)),
    )


class Expediente(Timestamped, table=True):
    __tablename__ = "expediente"
    __table_args__ = (
        UniqueConstraint("seia_id"),
        one_of("origin", ("seia", "platform"), "origin"),
        CheckConstraint("(origin = 'seia') = (seia_id IS NOT NULL)", name="origin_seia_id"),
        CheckConstraint("seia_id > 0", name="seia_id_positive"),
        one_of("instrument", INSTRUMENTS, "instrument"),
        one_of("listing_status", LISTING_STATUSES, "listing_status"),
        one_of("location_quality", LOCATION_QUALITIES, "location_quality"),
        CheckConstraint("(location IS NULL) = (location_quality = 'missing')", name="location_quality_matches"),
        CheckConstraint("investment_usd >= 0", name="investment_non_negative"),
        Index(None, "location", postgresql_using="gist"),
        Index(None, "listing_status"),
        Index(None, "instrument"),
        Index(None, "filed_on"),
    )
    model_config = ConfigDict(arbitrary_types_allowed=True)  # type: ignore[assignment]  # geography values are WKBElement

    id: int = id_field()  # set by the database at flush; never read before
    project_id: int = fk_field("project.id")
    seia_id: int | None = Field(default=None, sa_type=BigInteger, description="e-SEIA id_expediente (exceeds int4).")
    origin: str = Field(default="seia", max_length=10)
    name: str
    instrument: str | None = Field(default=None, sa_type=CHAR(3))
    listing_status: str | None = Field(default=None, max_length=40, description="As e-SEIA states it; never inferred.")
    titular_name: str | None = Field(default=None, description="As e-SEIA publishes it (HIF-26).")
    titular_id: int | None = fk_field("organization.id", nullable=True)
    location: WKBElement | None = Field(default=None, sa_type=Geography("POINT", srid=SRID, spatial_index=False))
    location_quality: str = Field(default="missing", max_length=12)
    typology_letter: str | None = Field(default=None, max_length=10)
    typology_name: str | None = None
    region_label: str | None = Field(default=None, max_length=20)
    comunas_text: str | None = None
    evaluating_office_id: int | None = fk_field("organization.id", nullable=True)
    filed_on: date | None = None
    qualified_on: date | None = None
    modified_on: date | None = None
    investment_usd: Decimal | None = Field(default=None, sa_type=Numeric(18, 2))
    url: str | None = None
    attributes: dict[str, Any] = jsonb_field()
    content_sha256: str | None = content_hash_field()
    import_run_id: int | None = import_run_field()


class ExpedienteComuna(Timestamped, table=True):
    """A comuna an expediente lies in: ``listed`` by the source, or found from the ``point``."""

    __tablename__ = "expediente_comuna"
    __table_args__ = (one_of("basis", ("listed", "point"), "basis"),)

    expediente_id: int = Field(primary_key=True, foreign_key="expediente.id", ondelete="RESTRICT", sa_type=BigInteger)
    comuna_cut: str = Field(
        primary_key=True, foreign_key="comuna.cut", ondelete="RESTRICT", sa_type=CHAR(5), index=True
    )
    basis: str = Field(primary_key=True, max_length=10)


class ExpedienteLink(Timestamped, table=True):
    __tablename__ = "expediente_link"
    __table_args__ = (
        UniqueConstraint("from_expediente_id", "to_expediente_id", "kind"),
        one_of("kind", LINK_KINDS, "kind"),
        CheckConstraint("from_expediente_id <> to_expediente_id", name="not_self"),
    )

    id: int = id_field()  # set by the database at flush; never read before
    from_expediente_id: int = fk_field("expediente.id")
    to_expediente_id: int = fk_field("expediente.id")
    kind: str = Field(max_length=20)


class Typology(Timestamped, table=True):
    """An RSEIA art. 3 typology under one regulation version (thresholds change: DS 17/2025)."""

    __tablename__ = "typology"
    __table_args__ = (
        UniqueConstraint("code", "regulation"),
        CheckConstraint("valid_to IS NULL OR valid_to > valid_from", name="validity"),
    )

    id: int = id_field()  # set by the database at flush; never read before
    code: str = Field(max_length=10)
    regulation: str = Field(max_length=20)
    title: str
    threshold_text: str | None = None
    valid_from: date | None = None
    valid_to: date | None = None
