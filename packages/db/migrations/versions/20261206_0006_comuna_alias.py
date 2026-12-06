"""HIF-86: comuna_alias, the other names sources give a comuna (design §5.2)

Revision ID: 0006
Revises: 0005
Create Date: 2026-12-06
"""

from collections.abc import Sequence

import sqlalchemy as sa
import sqlmodel  # SQLModel tables render their strings as sqlmodel.sql.sqltypes.AutoString
from alembic import op

revision: str = "0006"
down_revision: str | None = "0005"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "comuna_alias",
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("alias_key", sqlmodel.sql.sqltypes.AutoString(), nullable=False),
        sa.Column("comuna_cut", sa.CHAR(length=5), nullable=False),
        sa.Column("note", sqlmodel.sql.sqltypes.AutoString(), nullable=True),
        sa.Column("content_sha256", sqlmodel.sql.sqltypes.AutoString(length=64), nullable=True),
        sa.Column("import_run_id", sa.BigInteger(), nullable=True),
        sa.CheckConstraint("alias_key ~ '^[a-z0-9]+( [a-z0-9]+)*$'", name=op.f("ck_comuna_alias_alias_key_normalised")),
        sa.ForeignKeyConstraint(
            ["comuna_cut"], ["comuna.cut"], name=op.f("fk_comuna_alias_comuna_cut_comuna"), ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(
            ["import_run_id"],
            ["import_run.id"],
            name=op.f("fk_comuna_alias_import_run_id_import_run"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("alias_key", name=op.f("pk_comuna_alias")),
    )
    op.create_index(op.f("ix_comuna_alias_comuna_cut"), "comuna_alias", ["comuna_cut"], unique=False)
    op.create_index(op.f("ix_comuna_alias_import_run_id"), "comuna_alias", ["import_run_id"], unique=False)


def downgrade() -> None:
    op.drop_index(op.f("ix_comuna_alias_import_run_id"), table_name="comuna_alias")
    op.drop_index(op.f("ix_comuna_alias_comuna_cut"), table_name="comuna_alias")
    op.drop_table("comuna_alias")
