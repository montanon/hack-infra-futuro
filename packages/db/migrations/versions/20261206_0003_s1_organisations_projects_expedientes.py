"""S1 (HIF-60), part 2: organisations, projects and expedientes (design §5.3-5.4, ADR-0020)

Revision ID: 0003
Revises: 0002
Create Date: 2026-12-06
"""

from collections.abc import Sequence

import sqlalchemy as sa
import sqlmodel  # SQLModel tables render their strings as sqlmodel.sql.sqltypes.AutoString
from alembic import op
from geoalchemy2 import Geography
from sqlalchemy.dialects import postgresql

revision: str = "0003"
down_revision: str | None = "0002"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "project",
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("id", sa.BigInteger(), nullable=False),
        sa.Column("key", sqlmodel.sql.sqltypes.AutoString(length=120), nullable=False),
        sa.Column("name", sqlmodel.sql.sqltypes.AutoString(), nullable=False),
        sa.Column("merged_into_id", sa.BigInteger(), nullable=True),
        sa.Column("merge_basis", sqlmodel.sql.sqltypes.AutoString(length=20), nullable=True),
        sa.CheckConstraint("key ~ '^[a-z_]+:.+$'", name=op.f("ck_project_key_format")),
        sa.CheckConstraint(
            "merge_basis IN ('modification_of', 'refiling_of', 'filed_as', 'curated')",
            name=op.f("ck_project_merge_basis"),
        ),
        sa.CheckConstraint(
            "(merged_into_id IS NULL) = (merge_basis IS NULL)", name=op.f("ck_project_merge_basis_iff_merged")
        ),
        sa.CheckConstraint("merged_into_id <> id", name=op.f("ck_project_not_merged_into_self")),
        sa.ForeignKeyConstraint(
            ["merged_into_id"], ["project.id"], name=op.f("fk_project_merged_into_id_project"), ondelete="RESTRICT"
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_project")),
        sa.UniqueConstraint("key", name=op.f("uq_project_key")),
    )
    op.create_index(op.f("ix_project_merged_into_id"), "project", ["merged_into_id"], unique=False)
    op.create_table(
        "typology",
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("id", sa.BigInteger(), nullable=False),
        sa.Column("code", sqlmodel.sql.sqltypes.AutoString(length=10), nullable=False),
        sa.Column("regulation", sqlmodel.sql.sqltypes.AutoString(length=20), nullable=False),
        sa.Column("title", sqlmodel.sql.sqltypes.AutoString(), nullable=False),
        sa.Column("threshold_text", sqlmodel.sql.sqltypes.AutoString(), nullable=True),
        sa.Column("valid_from", sa.Date(), nullable=True),
        sa.Column("valid_to", sa.Date(), nullable=True),
        sa.CheckConstraint("valid_to IS NULL OR valid_to > valid_from", name=op.f("ck_typology_validity")),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_typology")),
        sa.UniqueConstraint("code", "regulation", name=op.f("uq_typology_code_regulation")),
    )
    op.create_table(
        "organization",
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("id", sa.BigInteger(), nullable=False),
        sa.Column("slug", sqlmodel.sql.sqltypes.AutoString(length=100), nullable=False),
        sa.Column("name", sqlmodel.sql.sqltypes.AutoString(), nullable=False),
        sa.Column("kind", sqlmodel.sql.sqltypes.AutoString(length=30), nullable=False),
        sa.Column("rut", sqlmodel.sql.sqltypes.AutoString(length=10), nullable=True),
        sa.Column("region_code", sa.SmallInteger(), nullable=True),
        sa.Column("parent_id", sa.BigInteger(), nullable=True),
        sa.Column("attributes", postgresql.JSONB(astext_type=sa.Text()), server_default="{}", nullable=False),
        sa.Column("content_sha256", sqlmodel.sql.sqltypes.AutoString(length=64), nullable=True),
        sa.Column("import_run_id", sa.BigInteger(), nullable=True),
        sa.CheckConstraint(
            "kind IN ('sea_office', 'sea_commission', 'agency', 'municipality', 'regional_government', 'court', 'ministry', 'company', 'civil_society', 'other')",
            name=op.f("ck_organization_kind"),
        ),
        sa.CheckConstraint("rut ~ '^[0-9]{7,8}-[0-9K]$'", name=op.f("ck_organization_rut_format")),
        sa.ForeignKeyConstraint(
            ["import_run_id"],
            ["import_run.id"],
            name=op.f("fk_organization_import_run_id_import_run"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["parent_id"], ["organization.id"], name=op.f("fk_organization_parent_id_organization"), ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(
            ["region_code"], ["region.code"], name=op.f("fk_organization_region_code_region"), ondelete="RESTRICT"
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_organization")),
        sa.UniqueConstraint("rut", name=op.f("uq_organization_rut")),
        sa.UniqueConstraint("slug", name=op.f("uq_organization_slug")),
    )
    op.create_index(op.f("ix_organization_import_run_id"), "organization", ["import_run_id"], unique=False)
    op.create_index(op.f("ix_organization_parent_id"), "organization", ["parent_id"], unique=False)
    op.create_index(op.f("ix_organization_region_code"), "organization", ["region_code"], unique=False)
    op.create_table(
        "expediente",
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("id", sa.BigInteger(), nullable=False),
        sa.Column("project_id", sa.BigInteger(), nullable=False),
        sa.Column("seia_id", sa.BigInteger(), nullable=True),
        sa.Column("origin", sqlmodel.sql.sqltypes.AutoString(length=10), nullable=False),
        sa.Column("name", sqlmodel.sql.sqltypes.AutoString(), nullable=False),
        sa.Column("instrument", sa.CHAR(length=3), nullable=True),
        sa.Column("listing_status", sqlmodel.sql.sqltypes.AutoString(length=40), nullable=True),
        sa.Column("titular_name", sqlmodel.sql.sqltypes.AutoString(), nullable=True),
        sa.Column("titular_id", sa.BigInteger(), nullable=True),
        sa.Column(
            "location",
            Geography(
                geometry_type="POINT",
                srid=4326,
                dimension=2,
                spatial_index=False,
                from_text="ST_GeogFromText",
                name="geography",
            ),
            nullable=True,
        ),
        sa.Column("location_quality", sqlmodel.sql.sqltypes.AutoString(length=12), nullable=False),
        sa.Column("typology_letter", sqlmodel.sql.sqltypes.AutoString(length=10), nullable=True),
        sa.Column("typology_name", sqlmodel.sql.sqltypes.AutoString(), nullable=True),
        sa.Column("region_label", sqlmodel.sql.sqltypes.AutoString(length=20), nullable=True),
        sa.Column("comunas_text", sqlmodel.sql.sqltypes.AutoString(), nullable=True),
        sa.Column("evaluating_office_id", sa.BigInteger(), nullable=True),
        sa.Column("filed_on", sa.Date(), nullable=True),
        sa.Column("qualified_on", sa.Date(), nullable=True),
        sa.Column("modified_on", sa.Date(), nullable=True),
        sa.Column("investment_usd", sa.Numeric(precision=18, scale=2), nullable=True),
        sa.Column("url", sqlmodel.sql.sqltypes.AutoString(), nullable=True),
        sa.Column("attributes", postgresql.JSONB(astext_type=sa.Text()), server_default="{}", nullable=False),
        sa.Column("content_sha256", sqlmodel.sql.sqltypes.AutoString(length=64), nullable=True),
        sa.Column("import_run_id", sa.BigInteger(), nullable=True),
        sa.CheckConstraint(
            "(location IS NULL) = (location_quality = 'missing')", name=op.f("ck_expediente_location_quality_matches")
        ),
        sa.CheckConstraint("(origin = 'seia') = (seia_id IS NOT NULL)", name=op.f("ck_expediente_origin_seia_id")),
        sa.CheckConstraint("instrument IN ('DIA', 'EIA')", name=op.f("ck_expediente_instrument")),
        sa.CheckConstraint(
            "listing_status IN ('En Admisión', 'En Calificación', 'Aprobado', 'Rechazado', 'No Admitido a Tramitación', 'No calificado', 'Desistido', 'Abandonado', 'Caducado', 'Revocado', 'Renuncia RCA')",
            name=op.f("ck_expediente_listing_status"),
        ),
        sa.CheckConstraint(
            "location_quality IN ('surveyed', 'placeholder', 'missing')", name=op.f("ck_expediente_location_quality")
        ),
        sa.CheckConstraint("origin IN ('seia', 'platform')", name=op.f("ck_expediente_origin")),
        sa.CheckConstraint("investment_usd >= 0", name=op.f("ck_expediente_investment_non_negative")),
        sa.CheckConstraint("seia_id > 0", name=op.f("ck_expediente_seia_id_positive")),
        sa.ForeignKeyConstraint(
            ["evaluating_office_id"],
            ["organization.id"],
            name=op.f("fk_expediente_evaluating_office_id_organization"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["import_run_id"],
            ["import_run.id"],
            name=op.f("fk_expediente_import_run_id_import_run"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["project_id"], ["project.id"], name=op.f("fk_expediente_project_id_project"), ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(
            ["titular_id"], ["organization.id"], name=op.f("fk_expediente_titular_id_organization"), ondelete="RESTRICT"
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_expediente")),
        sa.UniqueConstraint("seia_id", name=op.f("uq_expediente_seia_id")),
    )
    op.create_index(op.f("ix_expediente_evaluating_office_id"), "expediente", ["evaluating_office_id"], unique=False)
    op.create_index(op.f("ix_expediente_filed_on"), "expediente", ["filed_on"], unique=False)
    op.create_index(op.f("ix_expediente_import_run_id"), "expediente", ["import_run_id"], unique=False)
    op.create_index(op.f("ix_expediente_instrument"), "expediente", ["instrument"], unique=False)
    op.create_index(op.f("ix_expediente_listing_status"), "expediente", ["listing_status"], unique=False)
    op.create_index(op.f("ix_expediente_location"), "expediente", ["location"], unique=False, postgresql_using="gist")
    op.create_index(op.f("ix_expediente_project_id"), "expediente", ["project_id"], unique=False)
    op.create_index(op.f("ix_expediente_titular_id"), "expediente", ["titular_id"], unique=False)
    op.create_table(
        "organization_alias",
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("id", sa.BigInteger(), nullable=False),
        sa.Column("organization_id", sa.BigInteger(), nullable=False),
        sa.Column("scheme", sqlmodel.sql.sqltypes.AutoString(length=40), nullable=False),
        sa.Column("alias", sqlmodel.sql.sqltypes.AutoString(), nullable=False),
        sa.ForeignKeyConstraint(
            ["organization_id"],
            ["organization.id"],
            name=op.f("fk_organization_alias_organization_id_organization"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_organization_alias")),
        sa.UniqueConstraint("scheme", "alias", name=op.f("uq_organization_alias_scheme_alias")),
    )
    op.create_index(
        op.f("ix_organization_alias_organization_id"), "organization_alias", ["organization_id"], unique=False
    )
    op.create_table(
        "expediente_comuna",
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("expediente_id", sa.BigInteger(), nullable=False),
        sa.Column("comuna_cut", sa.CHAR(length=5), nullable=False),
        sa.Column("basis", sqlmodel.sql.sqltypes.AutoString(length=10), nullable=False),
        sa.CheckConstraint("basis IN ('listed', 'point')", name=op.f("ck_expediente_comuna_basis")),
        sa.ForeignKeyConstraint(
            ["comuna_cut"], ["comuna.cut"], name=op.f("fk_expediente_comuna_comuna_cut_comuna"), ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(
            ["expediente_id"],
            ["expediente.id"],
            name=op.f("fk_expediente_comuna_expediente_id_expediente"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("expediente_id", "comuna_cut", "basis", name=op.f("pk_expediente_comuna")),
    )
    op.create_index(op.f("ix_expediente_comuna_comuna_cut"), "expediente_comuna", ["comuna_cut"], unique=False)
    op.create_table(
        "expediente_link",
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("id", sa.BigInteger(), nullable=False),
        sa.Column("from_expediente_id", sa.BigInteger(), nullable=False),
        sa.Column("to_expediente_id", sa.BigInteger(), nullable=False),
        sa.Column("kind", sqlmodel.sql.sqltypes.AutoString(length=20), nullable=False),
        sa.CheckConstraint(
            "kind IN ('modification_of', 'refiling_of', 'filed_as')", name=op.f("ck_expediente_link_kind")
        ),
        sa.CheckConstraint("from_expediente_id <> to_expediente_id", name=op.f("ck_expediente_link_not_self")),
        sa.ForeignKeyConstraint(
            ["from_expediente_id"],
            ["expediente.id"],
            name=op.f("fk_expediente_link_from_expediente_id_expediente"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["to_expediente_id"],
            ["expediente.id"],
            name=op.f("fk_expediente_link_to_expediente_id_expediente"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_expediente_link")),
        sa.UniqueConstraint(
            "from_expediente_id",
            "to_expediente_id",
            "kind",
            name=op.f("uq_expediente_link_from_expediente_id_to_expediente_id_kind"),
        ),
    )
    op.create_index(
        op.f("ix_expediente_link_from_expediente_id"), "expediente_link", ["from_expediente_id"], unique=False
    )
    op.create_index(op.f("ix_expediente_link_to_expediente_id"), "expediente_link", ["to_expediente_id"], unique=False)


def downgrade() -> None:
    op.drop_index(op.f("ix_expediente_link_to_expediente_id"), table_name="expediente_link")
    op.drop_index(op.f("ix_expediente_link_from_expediente_id"), table_name="expediente_link")
    op.drop_table("expediente_link")
    op.drop_index(op.f("ix_expediente_comuna_comuna_cut"), table_name="expediente_comuna")
    op.drop_table("expediente_comuna")
    op.drop_index(op.f("ix_organization_alias_organization_id"), table_name="organization_alias")
    op.drop_table("organization_alias")
    op.drop_index(op.f("ix_expediente_titular_id"), table_name="expediente")
    op.drop_index(op.f("ix_expediente_project_id"), table_name="expediente")
    op.drop_index(op.f("ix_expediente_location"), table_name="expediente", postgresql_using="gist")
    op.drop_index(op.f("ix_expediente_listing_status"), table_name="expediente")
    op.drop_index(op.f("ix_expediente_instrument"), table_name="expediente")
    op.drop_index(op.f("ix_expediente_import_run_id"), table_name="expediente")
    op.drop_index(op.f("ix_expediente_filed_on"), table_name="expediente")
    op.drop_index(op.f("ix_expediente_evaluating_office_id"), table_name="expediente")
    op.drop_table("expediente")
    op.drop_index(op.f("ix_organization_region_code"), table_name="organization")
    op.drop_index(op.f("ix_organization_parent_id"), table_name="organization")
    op.drop_index(op.f("ix_organization_import_run_id"), table_name="organization")
    op.drop_table("organization")
    op.drop_table("typology")
    op.drop_index(op.f("ix_project_merged_into_id"), table_name="project")
    op.drop_table("project")
