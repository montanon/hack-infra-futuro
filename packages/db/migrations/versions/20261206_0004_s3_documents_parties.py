"""S3 (HIF-63): documents, parties and files (design §5.6, ADR-0020)

Revision ID: 0004
Revises: 0003
Create Date: 2026-12-06
"""

from collections.abc import Sequence

import sqlalchemy as sa
import sqlmodel  # SQLModel tables render their strings as sqlmodel.sql.sqltypes.AutoString
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0004"
down_revision: str | None = "0003"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "document_type",
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("id", sa.BigInteger(), nullable=False),
        sa.Column("slug", sqlmodel.sql.sqltypes.AutoString(length=100), nullable=False),
        sa.Column("name", sqlmodel.sql.sqltypes.AutoString(), nullable=False),
        sa.Column("category", sqlmodel.sql.sqltypes.AutoString(length=20), nullable=False),
        sa.CheckConstraint(
            "category IN ('filing', 'request', 'publicity', 'pronouncement', 'icsara', 'adenda', 'clock', 'pac', 'field_visit', 'committee', 'decision', 'rca', 'recurso', 'judicial', 'notice', 'other')",
            name=op.f("ck_document_type_category"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_document_type")),
        sa.UniqueConstraint("name", name=op.f("uq_document_type_name")),
        sa.UniqueConstraint("slug", name=op.f("uq_document_type_slug")),
    )
    op.create_table(
        "party",
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("id", sa.BigInteger(), nullable=False),
        sa.Column("expediente_id", sa.BigInteger(), nullable=True),
        sa.Column("project_id", sa.BigInteger(), nullable=True),
        sa.Column("kind", sqlmodel.sql.sqltypes.AutoString(length=20), nullable=False),
        sa.Column("organization_id", sa.BigInteger(), nullable=True),
        sa.Column("role", sqlmodel.sql.sqltypes.AutoString(length=40), nullable=False),
        sa.Column("appearance_ref", sqlmodel.sql.sqltypes.AutoString(length=200), nullable=True),
        sa.Column("member_count", sa.SmallInteger(), nullable=True),
        sa.Column("label", sqlmodel.sql.sqltypes.AutoString(), nullable=True),
        sa.Column("content_sha256", sqlmodel.sql.sqltypes.AutoString(length=64), nullable=True),
        sa.Column("import_run_id", sa.BigInteger(), nullable=True),
        sa.CheckConstraint(
            "(appearance_ref IS NULL) = (kind = 'organization')", name=op.f("ck_party_appearance_iff_person")
        ),
        sa.CheckConstraint(
            "(organization_id IS NOT NULL) = (kind = 'organization')", name=op.f("ck_party_organization_iff_kind")
        ),
        sa.CheckConstraint("kind IN ('organization', 'natural_person', 'group')", name=op.f("ck_party_kind")),
        sa.CheckConstraint(
            "member_count IS NULL OR (kind = 'group' AND member_count >= 2)", name=op.f("ck_party_member_count_group")
        ),
        sa.CheckConstraint("num_nonnulls(expediente_id, project_id) = 1", name=op.f("ck_party_one_owner")),
        sa.ForeignKeyConstraint(
            ["expediente_id"], ["expediente.id"], name=op.f("fk_party_expediente_id_expediente"), ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(
            ["import_run_id"], ["import_run.id"], name=op.f("fk_party_import_run_id_import_run"), ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(
            ["organization_id"],
            ["organization.id"],
            name=op.f("fk_party_organization_id_organization"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["project_id"], ["project.id"], name=op.f("fk_party_project_id_project"), ondelete="RESTRICT"
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_party")),
        sa.UniqueConstraint(
            "expediente_id",
            "project_id",
            "role",
            "organization_id",
            "appearance_ref",
            name=op.f("uq_party_natural_key"),
            postgresql_nulls_not_distinct=True,
        ),
    )
    op.create_index(op.f("ix_party_expediente_id"), "party", ["expediente_id"], unique=False)
    op.create_index(op.f("ix_party_import_run_id"), "party", ["import_run_id"], unique=False)
    op.create_index(op.f("ix_party_organization_id"), "party", ["organization_id"], unique=False)
    op.create_index(op.f("ix_party_project_id"), "party", ["project_id"], unique=False)
    op.create_table(
        "document",
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("id", sa.BigInteger(), nullable=False),
        sa.Column("expediente_id", sa.BigInteger(), nullable=True),
        sa.Column("project_id", sa.BigInteger(), nullable=True),
        sa.Column("source_ref", sqlmodel.sql.sqltypes.AutoString(length=300), nullable=False),
        sa.Column("index_seia_id", sa.BigInteger(), nullable=True),
        sa.Column("part", sqlmodel.sql.sqltypes.AutoString(length=20), nullable=True),
        sa.Column("row_no", sa.Integer(), nullable=True),
        sa.Column("folio", sqlmodel.sql.sqltypes.AutoString(length=40), nullable=True),
        sa.Column("official_number", sqlmodel.sql.sqltypes.AutoString(length=80), nullable=True),
        sa.Column("document_type_id", sa.BigInteger(), nullable=True),
        sa.Column("sender_party_id", sa.BigInteger(), nullable=True),
        sa.Column("generated_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("seia_document_id", sa.BigInteger(), nullable=True),
        sa.Column("parent_document_id", sa.BigInteger(), nullable=True),
        sa.Column("tier", sa.SmallInteger(), nullable=True),
        sa.Column("attributes", postgresql.JSONB(astext_type=sa.Text()), server_default="{}", nullable=False),
        sa.Column("content_sha256", sqlmodel.sql.sqltypes.AutoString(length=64), nullable=True),
        sa.Column("import_run_id", sa.BigInteger(), nullable=True),
        sa.CheckConstraint("part IN ('evaluacion', 'recursos', 'pac', 'judicial')", name=op.f("ck_document_part")),
        sa.CheckConstraint("num_nonnulls(expediente_id, project_id) = 1", name=op.f("ck_document_one_owner")),
        sa.CheckConstraint("parent_document_id <> id", name=op.f("ck_document_not_own_parent")),
        sa.CheckConstraint("tier IN (1, 2)", name=op.f("ck_document_tier")),
        sa.ForeignKeyConstraint(
            ["document_type_id"],
            ["document_type.id"],
            name=op.f("fk_document_document_type_id_document_type"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["expediente_id"], ["expediente.id"], name=op.f("fk_document_expediente_id_expediente"), ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(
            ["import_run_id"], ["import_run.id"], name=op.f("fk_document_import_run_id_import_run"), ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(
            ["parent_document_id"],
            ["document.id"],
            name=op.f("fk_document_parent_document_id_document"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["project_id"], ["project.id"], name=op.f("fk_document_project_id_project"), ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(
            ["sender_party_id"], ["party.id"], name=op.f("fk_document_sender_party_id_party"), ondelete="RESTRICT"
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_document")),
        sa.UniqueConstraint(
            "expediente_id",
            "project_id",
            "source_ref",
            name=op.f("uq_document_expediente_id_project_id_source_ref"),
            postgresql_nulls_not_distinct=True,
        ),
    )
    op.create_index(op.f("ix_document_document_type_id"), "document", ["document_type_id"], unique=False)
    op.create_index(op.f("ix_document_expediente_id"), "document", ["expediente_id"], unique=False)
    op.create_index(
        op.f("ix_document_expediente_id_part_index_seia_id_row_no"),
        "document",
        ["expediente_id", "part", "index_seia_id", "row_no"],
        unique=False,
    )
    op.create_index(op.f("ix_document_folio"), "document", ["folio"], unique=False)
    op.create_index(op.f("ix_document_generated_at"), "document", ["generated_at"], unique=False)
    op.create_index(op.f("ix_document_import_run_id"), "document", ["import_run_id"], unique=False)
    op.create_index(op.f("ix_document_parent_document_id"), "document", ["parent_document_id"], unique=False)
    op.create_index(op.f("ix_document_project_id"), "document", ["project_id"], unique=False)
    op.create_index(op.f("ix_document_seia_document_id"), "document", ["seia_document_id"], unique=False)
    op.create_index(op.f("ix_document_sender_party_id"), "document", ["sender_party_id"], unique=False)
    op.create_table(
        "document_file",
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("id", sa.BigInteger(), nullable=False),
        sa.Column("document_id", sa.BigInteger(), nullable=False),
        sa.Column("storage", sqlmodel.sql.sqltypes.AutoString(length=20), nullable=False),
        sa.Column("path", sqlmodel.sql.sqltypes.AutoString(), nullable=False),
        sa.Column("locator", sqlmodel.sql.sqltypes.AutoString(length=60), nullable=True),
        sa.Column("sha256", sqlmodel.sql.sqltypes.AutoString(length=64), nullable=True),
        sa.Column("bytes", sa.BigInteger(), nullable=True),
        sa.Column("media_type", sqlmodel.sql.sqltypes.AutoString(length=100), nullable=True),
        sa.Column("content_sha256", sqlmodel.sql.sqltypes.AutoString(length=64), nullable=True),
        sa.Column("import_run_id", sa.BigInteger(), nullable=True),
        sa.CheckConstraint("sha256 IS NULL OR sha256 ~ '^[0-9a-f]{64}$'", name=op.f("ck_document_file_sha256_hex")),
        sa.CheckConstraint(
            "storage IN ('data-seia', 'seed', 'object-store', 'seia-url')", name=op.f("ck_document_file_storage")
        ),
        sa.CheckConstraint("bytes IS NULL OR bytes >= 0", name=op.f("ck_document_file_bytes_non_negative")),
        sa.ForeignKeyConstraint(
            ["document_id"], ["document.id"], name=op.f("fk_document_file_document_id_document"), ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(
            ["import_run_id"],
            ["import_run.id"],
            name=op.f("fk_document_file_import_run_id_import_run"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_document_file")),
        sa.UniqueConstraint("document_id", "locator", name=op.f("uq_document_file_document_id_locator")),
        sa.UniqueConstraint("storage", "path", name=op.f("uq_document_file_storage_path")),
    )
    op.create_index(op.f("ix_document_file_document_id"), "document_file", ["document_id"], unique=False)
    op.create_index(op.f("ix_document_file_import_run_id"), "document_file", ["import_run_id"], unique=False)
    op.create_index(op.f("ix_document_file_locator"), "document_file", ["locator"], unique=False)
    op.create_index(op.f("ix_document_file_sha256"), "document_file", ["sha256"], unique=False)
    op.create_table(
        "document_recipient",
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("document_id", sa.BigInteger(), nullable=False),
        sa.Column("party_id", sa.BigInteger(), nullable=False),
        sa.ForeignKeyConstraint(
            ["document_id"],
            ["document.id"],
            name=op.f("fk_document_recipient_document_id_document"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["party_id"], ["party.id"], name=op.f("fk_document_recipient_party_id_party"), ondelete="RESTRICT"
        ),
        sa.PrimaryKeyConstraint("document_id", "party_id", name=op.f("pk_document_recipient")),
    )
    op.create_index(op.f("ix_document_recipient_party_id"), "document_recipient", ["party_id"], unique=False)


def downgrade() -> None:
    op.drop_index(op.f("ix_document_recipient_party_id"), table_name="document_recipient")
    op.drop_table("document_recipient")
    op.drop_index(op.f("ix_document_file_sha256"), table_name="document_file")
    op.drop_index(op.f("ix_document_file_locator"), table_name="document_file")
    op.drop_index(op.f("ix_document_file_import_run_id"), table_name="document_file")
    op.drop_index(op.f("ix_document_file_document_id"), table_name="document_file")
    op.drop_table("document_file")
    op.drop_index(op.f("ix_document_sender_party_id"), table_name="document")
    op.drop_index(op.f("ix_document_seia_document_id"), table_name="document")
    op.drop_index(op.f("ix_document_project_id"), table_name="document")
    op.drop_index(op.f("ix_document_parent_document_id"), table_name="document")
    op.drop_index(op.f("ix_document_import_run_id"), table_name="document")
    op.drop_index(op.f("ix_document_generated_at"), table_name="document")
    op.drop_index(op.f("ix_document_folio"), table_name="document")
    op.drop_index(op.f("ix_document_expediente_id_part_index_seia_id_row_no"), table_name="document")
    op.drop_index(op.f("ix_document_expediente_id"), table_name="document")
    op.drop_index(op.f("ix_document_document_type_id"), table_name="document")
    op.drop_table("document")
    op.drop_index(op.f("ix_party_project_id"), table_name="party")
    op.drop_index(op.f("ix_party_organization_id"), table_name="party")
    op.drop_index(op.f("ix_party_import_run_id"), table_name="party")
    op.drop_index(op.f("ix_party_expediente_id"), table_name="party")
    op.drop_table("party")
    op.drop_table("document_type")
