"""S1 (HIF-60), part 1: provenance and territory (design §5.1-5.2, ADR-0020)

Revision ID: 0002
Revises: 0001
Create Date: 2026-12-06
"""

from collections.abc import Sequence

import sqlalchemy as sa
import sqlmodel  # SQLModel tables render their strings as sqlmodel.sql.sqltypes.AutoString
from alembic import op
from geoalchemy2 import Geometry
from sqlalchemy.dialects import postgresql

revision: str = "0002"
down_revision: str | None = "0001"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "data_source",
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("id", sa.BigInteger(), nullable=False),
        sa.Column("slug", sqlmodel.sql.sqltypes.AutoString(length=100), nullable=False),
        sa.Column("title", sqlmodel.sql.sqltypes.AutoString(), nullable=False),
        sa.Column("kind", sqlmodel.sql.sqltypes.AutoString(length=20), nullable=False),
        sa.Column("publisher", sqlmodel.sql.sqltypes.AutoString(), nullable=True),
        sa.Column("url", sqlmodel.sql.sqltypes.AutoString(), nullable=True),
        sa.Column("licence", sqlmodel.sql.sqltypes.AutoString(), nullable=True),
        sa.Column("personal_data_note", sqlmodel.sql.sqltypes.AutoString(), nullable=True),
        sa.CheckConstraint("kind IN ('file', 'api', 'scrape', 'manual', 'gold')", name=op.f("ck_data_source_kind")),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_data_source")),
        sa.UniqueConstraint("slug", name=op.f("uq_data_source_slug")),
    )
    op.create_table(
        "import_run",
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("id", sa.BigInteger(), nullable=False),
        sa.Column("data_source_id", sa.BigInteger(), nullable=False),
        sa.Column("adapter_version", sqlmodel.sql.sqltypes.AutoString(length=40), nullable=False),
        sa.Column("status", sqlmodel.sql.sqltypes.AutoString(length=10), nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("finished_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("params", postgresql.JSONB(astext_type=sa.Text()), server_default="{}", nullable=False),
        sa.Column("input_sha256", sqlmodel.sql.sqltypes.AutoString(length=64), nullable=True),
        sa.Column("inserted", sa.Integer(), nullable=False),
        sa.Column("updated", sa.Integer(), nullable=False),
        sa.Column("unchanged", sa.Integer(), nullable=False),
        sa.Column("rejected", sa.Integer(), nullable=False),
        sa.Column("error", sqlmodel.sql.sqltypes.AutoString(), nullable=True),
        sa.CheckConstraint("status IN ('running', 'ok', 'failed')", name=op.f("ck_import_run_status")),
        sa.CheckConstraint(
            "inserted >= 0 AND updated >= 0 AND unchanged >= 0 AND rejected >= 0", name=op.f("ck_import_run_counts")
        ),
        sa.ForeignKeyConstraint(
            ["data_source_id"],
            ["data_source.id"],
            name=op.f("fk_import_run_data_source_id_data_source"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_import_run")),
    )
    op.create_index(op.f("ix_import_run_data_source_id"), "import_run", ["data_source_id"], unique=False)
    op.create_index(
        op.f("ix_import_run_data_source_id_started_at"), "import_run", ["data_source_id", "started_at"], unique=False
    )
    op.create_table(
        "region",
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("code", sa.SmallInteger(), autoincrement=False, nullable=False),
        sa.Column("name", sqlmodel.sql.sqltypes.AutoString(), nullable=False),
        sa.Column("roman", sqlmodel.sql.sqltypes.AutoString(length=4), nullable=False),
        sa.Column(
            "geom",
            Geometry(
                geometry_type="MULTIPOLYGON",
                srid=4326,
                dimension=2,
                spatial_index=False,
                from_text="ST_GeomFromEWKT",
                name="geometry",
            ),
            nullable=True,
        ),
        sa.Column("content_sha256", sqlmodel.sql.sqltypes.AutoString(length=64), nullable=True),
        sa.Column("import_run_id", sa.BigInteger(), nullable=True),
        sa.CheckConstraint("code BETWEEN 1 AND 16", name=op.f("ck_region_code_range")),
        sa.ForeignKeyConstraint(
            ["import_run_id"], ["import_run.id"], name=op.f("fk_region_import_run_id_import_run"), ondelete="RESTRICT"
        ),
        sa.PrimaryKeyConstraint("code", name=op.f("pk_region")),
        sa.UniqueConstraint("roman", name=op.f("uq_region_roman")),
    )
    op.create_index(op.f("ix_region_geom"), "region", ["geom"], unique=False, postgresql_using="gist")
    op.create_index(op.f("ix_region_import_run_id"), "region", ["import_run_id"], unique=False)
    op.create_table(
        "source_record",
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("id", sa.BigInteger(), nullable=False),
        sa.Column("data_source_id", sa.BigInteger(), nullable=False),
        sa.Column("source_ref", sqlmodel.sql.sqltypes.AutoString(), nullable=False),
        sa.Column("payload", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("redacted_fields", postgresql.ARRAY(sa.Text()), server_default="{}", nullable=False),
        sa.Column("payload_sha256", sqlmodel.sql.sqltypes.AutoString(length=64), nullable=False),
        sa.Column("first_run_id", sa.BigInteger(), nullable=False),
        sa.Column("last_run_id", sa.BigInteger(), nullable=False),
        sa.Column("gone_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint("payload_sha256 ~ '^[0-9a-f]{64}$'", name=op.f("ck_source_record_payload_sha256_hex")),
        sa.ForeignKeyConstraint(
            ["data_source_id"],
            ["data_source.id"],
            name=op.f("fk_source_record_data_source_id_data_source"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["first_run_id"],
            ["import_run.id"],
            name=op.f("fk_source_record_first_run_id_import_run"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["last_run_id"],
            ["import_run.id"],
            name=op.f("fk_source_record_last_run_id_import_run"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_source_record")),
        sa.UniqueConstraint("data_source_id", "source_ref", name=op.f("uq_source_record_data_source_id_source_ref")),
    )
    op.create_index(op.f("ix_source_record_data_source_id"), "source_record", ["data_source_id"], unique=False)
    op.create_index(op.f("ix_source_record_first_run_id"), "source_record", ["first_run_id"], unique=False)
    op.create_index(op.f("ix_source_record_last_run_id"), "source_record", ["last_run_id"], unique=False)
    op.create_table(
        "comuna",
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("cut", sa.CHAR(length=5), nullable=False),
        sa.Column("region_code", sa.SmallInteger(), nullable=False),
        sa.Column("provincia_code", sa.SmallInteger(), nullable=True),
        sa.Column("name", sqlmodel.sql.sqltypes.AutoString(), nullable=False),
        sa.Column("name_key", sqlmodel.sql.sqltypes.AutoString(), nullable=False),
        sa.Column(
            "geom",
            Geometry(
                geometry_type="MULTIPOLYGON",
                srid=4326,
                dimension=2,
                spatial_index=False,
                from_text="ST_GeomFromEWKT",
                name="geometry",
            ),
            nullable=True,
        ),
        sa.Column("census", postgresql.JSONB(astext_type=sa.Text()), server_default="{}", nullable=False),
        sa.Column("content_sha256", sqlmodel.sql.sqltypes.AutoString(length=64), nullable=True),
        sa.Column("import_run_id", sa.BigInteger(), nullable=True),
        sa.CheckConstraint("cut ~ '^[0-9]{5}$'", name=op.f("ck_comuna_cut_digits")),
        sa.ForeignKeyConstraint(
            ["import_run_id"], ["import_run.id"], name=op.f("fk_comuna_import_run_id_import_run"), ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(
            ["region_code"], ["region.code"], name=op.f("fk_comuna_region_code_region"), ondelete="RESTRICT"
        ),
        sa.PrimaryKeyConstraint("cut", name=op.f("pk_comuna")),
        sa.UniqueConstraint("region_code", "name_key", name=op.f("uq_comuna_region_code_name_key")),
    )
    op.create_index(op.f("ix_comuna_geom"), "comuna", ["geom"], unique=False, postgresql_using="gist")
    op.create_index(op.f("ix_comuna_import_run_id"), "comuna", ["import_run_id"], unique=False)
    op.create_index(op.f("ix_comuna_region_code"), "comuna", ["region_code"], unique=False)
    op.create_table(
        "holiday",
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("id", sa.BigInteger(), nullable=False),
        sa.Column("day", sa.Date(), nullable=False),
        sa.Column("name", sqlmodel.sql.sqltypes.AutoString(), nullable=False),
        sa.Column("scope", sqlmodel.sql.sqltypes.AutoString(length=10), nullable=False),
        sa.Column("region_code", sa.SmallInteger(), nullable=True),
        sa.Column("legal_source", sqlmodel.sql.sqltypes.AutoString(), nullable=True),
        sa.CheckConstraint("(scope = 'national') = (region_code IS NULL)", name=op.f("ck_holiday_scope_region")),
        sa.CheckConstraint("scope IN ('national', 'regional')", name=op.f("ck_holiday_scope")),
        sa.ForeignKeyConstraint(
            ["region_code"], ["region.code"], name=op.f("fk_holiday_region_code_region"), ondelete="RESTRICT"
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_holiday")),
        sa.UniqueConstraint(
            "day", "region_code", name=op.f("uq_holiday_day_region_code"), postgresql_nulls_not_distinct=True
        ),
    )
    op.create_index(op.f("ix_holiday_region_code"), "holiday", ["region_code"], unique=False)
    op.create_table(
        "source_record_entity",
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("id", sa.BigInteger(), nullable=False),
        sa.Column("source_record_id", sa.BigInteger(), nullable=False),
        sa.Column("entity_type", sqlmodel.sql.sqltypes.AutoString(length=63), nullable=False),
        sa.Column("entity_key", sa.Text(), nullable=False),
        sa.ForeignKeyConstraint(
            ["source_record_id"],
            ["source_record.id"],
            name=op.f("fk_source_record_entity_source_record_id_source_record"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_source_record_entity")),
        sa.UniqueConstraint(
            "source_record_id",
            "entity_type",
            "entity_key",
            name=op.f("uq_source_record_entity_source_record_id_entity_type_entity_key"),
        ),
    )
    op.create_index(
        op.f("ix_source_record_entity_entity_type_entity_key"),
        "source_record_entity",
        ["entity_type", "entity_key"],
        unique=False,
    )
    op.create_index(
        op.f("ix_source_record_entity_source_record_id"), "source_record_entity", ["source_record_id"], unique=False
    )


def downgrade() -> None:
    op.drop_index(op.f("ix_source_record_entity_source_record_id"), table_name="source_record_entity")
    op.drop_index(op.f("ix_source_record_entity_entity_type_entity_key"), table_name="source_record_entity")
    op.drop_table("source_record_entity")
    op.drop_index(op.f("ix_holiday_region_code"), table_name="holiday")
    op.drop_table("holiday")
    op.drop_index(op.f("ix_comuna_region_code"), table_name="comuna")
    op.drop_index(op.f("ix_comuna_import_run_id"), table_name="comuna")
    op.drop_index(op.f("ix_comuna_geom"), table_name="comuna", postgresql_using="gist")
    op.drop_table("comuna")
    op.drop_index(op.f("ix_source_record_last_run_id"), table_name="source_record")
    op.drop_index(op.f("ix_source_record_first_run_id"), table_name="source_record")
    op.drop_index(op.f("ix_source_record_data_source_id"), table_name="source_record")
    op.drop_table("source_record")
    op.drop_index(op.f("ix_region_import_run_id"), table_name="region")
    op.drop_index(op.f("ix_region_geom"), table_name="region", postgresql_using="gist")
    op.drop_table("region")
    op.drop_index(op.f("ix_import_run_data_source_id_started_at"), table_name="import_run")
    op.drop_index(op.f("ix_import_run_data_source_id"), table_name="import_run")
    op.drop_table("import_run")
    op.drop_table("data_source")
