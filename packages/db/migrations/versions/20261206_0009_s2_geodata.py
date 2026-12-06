"""HIF-61: S2 geodata: geo_layer, geo_feature, geo_feature_part and project_part (design §5.10, §5.4)

Numbered 0009 after data-models' S5 (0007) and S7 (0008); whichever lands second re-chains its
down_revision.

Revision ID: 0009
Revises: 0006
Create Date: 2026-12-06
"""

from collections.abc import Sequence

import sqlalchemy as sa
import sqlmodel  # SQLModel tables render their strings as sqlmodel.sql.sqltypes.AutoString
from alembic import op
from geoalchemy2 import Geography, Geometry
from sqlalchemy.dialects import postgresql

revision: str = "0009"
down_revision: str | None = "0006"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # The composite GiST index on (geo_layer_id, geog) needs btree_gist for the bigint column.
    op.execute("CREATE EXTENSION IF NOT EXISTS btree_gist")
    op.create_table(
        "geo_layer",
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("id", sa.BigInteger(), nullable=False),
        sa.Column("slug", sqlmodel.sql.sqltypes.AutoString(length=200), nullable=False),
        sa.Column("title", sqlmodel.sql.sqltypes.AutoString(), nullable=False),
        sa.Column("theme", sqlmodel.sql.sqltypes.AutoString(length=60), nullable=True),
        sa.Column("art11_letters", postgresql.ARRAY(sa.Text()), server_default="{}", nullable=False),
        sa.Column("data_source_id", sa.BigInteger(), nullable=False),
        sa.Column("geometry_type", sqlmodel.sql.sqltypes.AutoString(length=40), nullable=True),
        sa.Column("feature_count", sa.Integer(), nullable=True),
        sa.Column("retrieved_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("licence", sqlmodel.sql.sqltypes.AutoString(), nullable=True),
        sa.Column("redacted_fields", postgresql.ARRAY(sa.Text()), server_default="{}", nullable=False),
        sa.Column("query_url", sqlmodel.sql.sqltypes.AutoString(), nullable=True),
        sa.Column("requires_token", sa.Boolean(), server_default=sa.false(), nullable=False),
        sa.Column("loaded", sa.Boolean(), server_default=sa.false(), nullable=False),
        sa.Column("content_sha256", sqlmodel.sql.sqltypes.AutoString(length=64), nullable=True),
        sa.Column("import_run_id", sa.BigInteger(), nullable=True),
        sa.CheckConstraint(
            "feature_count IS NULL OR feature_count >= 0", name=op.f("ck_geo_layer_feature_count_not_negative")
        ),
        sa.CheckConstraint("loaded OR query_url IS NOT NULL", name=op.f("ck_geo_layer_unloaded_has_query_url")),
        sa.ForeignKeyConstraint(
            ["data_source_id"],
            ["data_source.id"],
            name=op.f("fk_geo_layer_data_source_id_data_source"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["import_run_id"],
            ["import_run.id"],
            name=op.f("fk_geo_layer_import_run_id_import_run"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_geo_layer")),
        sa.UniqueConstraint("slug", name=op.f("uq_geo_layer_slug")),
    )
    op.create_index(op.f("ix_geo_layer_data_source_id"), "geo_layer", ["data_source_id"], unique=False)
    op.create_index(op.f("ix_geo_layer_import_run_id"), "geo_layer", ["import_run_id"], unique=False)
    op.create_table(
        "geo_feature",
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("id", sa.BigInteger(), nullable=False),
        sa.Column("geo_layer_id", sa.BigInteger(), nullable=False),
        sa.Column("source_ref", sqlmodel.sql.sqltypes.AutoString(), nullable=False),
        sa.Column("name", sqlmodel.sql.sqltypes.AutoString(), nullable=True),
        sa.Column(
            "geom",
            Geometry(
                srid=4326,
                dimension=2,
                spatial_index=False,
                from_text="ST_GeomFromEWKT",
                name="geometry",
                nullable=False,
            ),
            nullable=False,
        ),
        sa.Column("properties", postgresql.JSONB(astext_type=sa.Text()), server_default="{}", nullable=False),
        sa.Column("content_sha256", sqlmodel.sql.sqltypes.AutoString(length=64), nullable=True),
        sa.Column("import_run_id", sa.BigInteger(), nullable=True),
        sa.CheckConstraint("content_sha256 ~ '^[0-9a-f]{64}$'", name=op.f("ck_geo_feature_content_sha256_hex")),
        sa.ForeignKeyConstraint(
            ["geo_layer_id"], ["geo_layer.id"], name=op.f("fk_geo_feature_geo_layer_id_geo_layer"), ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(
            ["import_run_id"],
            ["import_run.id"],
            name=op.f("fk_geo_feature_import_run_id_import_run"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_geo_feature")),
        sa.UniqueConstraint("geo_layer_id", "source_ref", name=op.f("uq_geo_feature_geo_layer_id_source_ref")),
    )
    op.create_index(op.f("ix_geo_feature_geo_layer_id"), "geo_feature", ["geo_layer_id"], unique=False)
    op.create_index(op.f("ix_geo_feature_geom"), "geo_feature", ["geom"], unique=False, postgresql_using="gist")
    op.create_index(op.f("ix_geo_feature_import_run_id"), "geo_feature", ["import_run_id"], unique=False)
    op.create_table(
        "geo_feature_part",
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("id", sa.BigInteger(), nullable=False),
        sa.Column("geo_feature_id", sa.BigInteger(), nullable=False),
        sa.Column("geo_layer_id", sa.BigInteger(), nullable=False),
        sa.Column(
            "geog",
            Geography(
                srid=4326,
                dimension=2,
                spatial_index=False,
                from_text="ST_GeogFromText",
                name="geography",
                nullable=False,
            ),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["geo_feature_id"],
            ["geo_feature.id"],
            name=op.f("fk_geo_feature_part_geo_feature_id_geo_feature"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["geo_layer_id"],
            ["geo_layer.id"],
            name=op.f("fk_geo_feature_part_geo_layer_id_geo_layer"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_geo_feature_part")),
    )
    op.create_index(op.f("ix_geo_feature_part_geo_feature_id"), "geo_feature_part", ["geo_feature_id"], unique=False)
    op.create_index(
        op.f("ix_geo_feature_part_geo_layer_id_geog"),
        "geo_feature_part",
        ["geo_layer_id", "geog"],
        unique=False,
        postgresql_using="gist",
    )
    op.create_table(
        "project_part",
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("id", sa.BigInteger(), nullable=False),
        sa.Column("expediente_id", sa.BigInteger(), nullable=False),
        sa.Column("data_source_id", sa.BigInteger(), nullable=False),
        sa.Column("source_ref", sqlmodel.sql.sqltypes.AutoString(), nullable=False),
        sa.Column("kind", sqlmodel.sql.sqltypes.AutoString(length=20), nullable=False),
        sa.Column("name", sqlmodel.sql.sqltypes.AutoString(), nullable=True),
        sa.Column("phase", sqlmodel.sql.sqltypes.AutoString(length=40), nullable=True),
        sa.Column(
            "geom",
            Geometry(
                srid=4326,
                dimension=2,
                spatial_index=False,
                from_text="ST_GeomFromEWKT",
                name="geometry",
                nullable=False,
            ),
            nullable=False,
        ),
        sa.Column("area_ha", sa.Numeric(precision=14, scale=4), nullable=True),
        sa.Column("properties", postgresql.JSONB(astext_type=sa.Text()), server_default="{}", nullable=False),
        sa.Column("content_sha256", sqlmodel.sql.sqltypes.AutoString(length=64), nullable=True),
        sa.Column("import_run_id", sa.BigInteger(), nullable=True),
        sa.CheckConstraint("content_sha256 ~ '^[0-9a-f]{64}$'", name=op.f("ck_project_part_content_sha256_hex")),
        sa.CheckConstraint("kind IN ('work', 'area_of_influence')", name=op.f("ck_project_part_kind")),
        sa.CheckConstraint("area_ha IS NULL OR area_ha >= 0", name=op.f("ck_project_part_area_not_negative")),
        sa.ForeignKeyConstraint(
            ["data_source_id"],
            ["data_source.id"],
            name=op.f("fk_project_part_data_source_id_data_source"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["expediente_id"],
            ["expediente.id"],
            name=op.f("fk_project_part_expediente_id_expediente"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["import_run_id"],
            ["import_run.id"],
            name=op.f("fk_project_part_import_run_id_import_run"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_project_part")),
        sa.UniqueConstraint("data_source_id", "source_ref", name=op.f("uq_project_part_data_source_id_source_ref")),
    )
    op.create_index(op.f("ix_project_part_data_source_id"), "project_part", ["data_source_id"], unique=False)
    op.create_index(op.f("ix_project_part_expediente_id"), "project_part", ["expediente_id"], unique=False)
    op.create_index(op.f("ix_project_part_geom"), "project_part", ["geom"], unique=False, postgresql_using="gist")
    op.create_index(op.f("ix_project_part_import_run_id"), "project_part", ["import_run_id"], unique=False)


def downgrade() -> None:
    # btree_gist stays: other schemas may use it, and it costs nothing installed.
    op.drop_index(op.f("ix_project_part_import_run_id"), table_name="project_part")
    op.drop_index(op.f("ix_project_part_geom"), table_name="project_part", postgresql_using="gist")
    op.drop_index(op.f("ix_project_part_expediente_id"), table_name="project_part")
    op.drop_index(op.f("ix_project_part_data_source_id"), table_name="project_part")
    op.drop_table("project_part")
    op.drop_index(op.f("ix_geo_feature_part_geo_layer_id_geog"), table_name="geo_feature_part", postgresql_using="gist")
    op.drop_index(op.f("ix_geo_feature_part_geo_feature_id"), table_name="geo_feature_part")
    op.drop_table("geo_feature_part")
    op.drop_index(op.f("ix_geo_feature_import_run_id"), table_name="geo_feature")
    op.drop_index(op.f("ix_geo_feature_geom"), table_name="geo_feature", postgresql_using="gist")
    op.drop_index(op.f("ix_geo_feature_geo_layer_id"), table_name="geo_feature")
    op.drop_table("geo_feature")
    op.drop_index(op.f("ix_geo_layer_import_run_id"), table_name="geo_layer")
    op.drop_index(op.f("ix_geo_layer_data_source_id"), table_name="geo_layer")
    op.drop_table("geo_layer")
