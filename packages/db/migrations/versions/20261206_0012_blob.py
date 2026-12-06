"""HIF-104: content-addressed blobs, and the document file's link to one

Revision ID: 0012
Revises: 0009
Create Date: 2026-12-06
"""

from collections.abc import Sequence

import sqlalchemy as sa
import sqlmodel  # SQLModel tables render their strings as sqlmodel.sql.sqltypes.AutoString
from alembic import op

revision: str = "0012"
down_revision: str | None = "0011"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

CONTENT_TYPES = (
    "'application/pdf', 'application/zip', 'application/vnd.rar', 'application/xml', 'text/html', "
    "'text/plain', 'text/tab-separated-values', 'image/png', 'image/jpeg', 'image/tiff', "
    "'application/vnd.openxmlformats-officedocument', 'application/vnd.oasis.opendocument', "
    "'application/vnd.google-earth.kmz', 'application/octet-stream'"
)


def upgrade() -> None:
    op.create_table(
        "blob",
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("id", sa.BigInteger(), nullable=False),
        sa.Column("sha256", sqlmodel.sql.sqltypes.AutoString(length=64), nullable=False),
        sa.Column("key", sqlmodel.sql.sqltypes.AutoString(), nullable=False),
        sa.Column("bytes", sa.BigInteger(), nullable=False),
        sa.Column("content_type", sqlmodel.sql.sqltypes.AutoString(length=100), nullable=False),
        sa.Column("etag", sqlmodel.sql.sqltypes.AutoString(length=200), nullable=False),
        sa.Column("version_id", sqlmodel.sql.sqltypes.AutoString(length=200), nullable=False),
        sa.Column("verified_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.CheckConstraint("sha256 ~ '^[0-9a-f]{64}$'", name=op.f("ck_blob_sha256_hex")),
        sa.CheckConstraint("bytes >= 0", name=op.f("ck_blob_bytes_non_negative")),
        sa.CheckConstraint(
            "key = 'blobs/sha256/' || substr(sha256, 1, 2) || '/' || substr(sha256, 3, 2) || '/' || sha256",
            name=op.f("ck_blob_key_is_content_address"),
        ),
        sa.CheckConstraint(f"content_type IN ({CONTENT_TYPES})", name=op.f("ck_blob_content_type")),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_blob")),
        sa.UniqueConstraint("sha256", name=op.f("uq_blob_sha256")),
        sa.UniqueConstraint("key", name=op.f("uq_blob_key")),
    )
    op.add_column("document_file", sa.Column("blob_id", sa.BigInteger(), nullable=True))
    op.add_column("document_file", sa.Column("original_name", sqlmodel.sql.sqltypes.AutoString(), nullable=True))
    op.create_index(op.f("ix_document_file_blob_id"), "document_file", ["blob_id"], unique=False)
    op.create_foreign_key(
        op.f("fk_document_file_blob_id_blob"), "document_file", "blob", ["blob_id"], ["id"], ondelete="RESTRICT"
    )
    op.create_unique_constraint(op.f("uq_document_file_id_blob_id"), "document_file", ["id", "blob_id"])


def downgrade() -> None:
    op.drop_constraint(op.f("uq_document_file_id_blob_id"), "document_file", type_="unique")
    op.drop_constraint(op.f("fk_document_file_blob_id_blob"), "document_file", type_="foreignkey")
    op.drop_index(op.f("ix_document_file_blob_id"), table_name="document_file")
    op.drop_column("document_file", "original_name")
    op.drop_column("document_file", "blob_id")
    op.drop_table("blob")
