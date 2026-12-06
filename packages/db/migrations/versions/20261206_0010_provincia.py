"""HIF-102: provincia, so adapters recognise a province listed where a comuna belongs (design §5.2)

Numbered after 0007-0009 (in flight in other PRs, all on 0006); whichever lands later re-chains its
down_revision.

Revision ID: 0010
Revises: 0006
Create Date: 2026-12-06
"""

from collections.abc import Sequence

import sqlalchemy as sa
import sqlmodel  # SQLModel tables render their strings as sqlmodel.sql.sqltypes.AutoString
from alembic import op

revision: str = "0010"
down_revision: str | None = "0006"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "provincia",
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("code", sa.SmallInteger(), autoincrement=False, nullable=False),
        sa.Column("region_code", sa.SmallInteger(), nullable=False),
        sa.Column("name", sqlmodel.sql.sqltypes.AutoString(), nullable=False),
        sa.Column("name_key", sqlmodel.sql.sqltypes.AutoString(), nullable=False),
        sa.Column("content_sha256", sqlmodel.sql.sqltypes.AutoString(length=64), nullable=True),
        sa.Column("import_run_id", sa.BigInteger(), nullable=True),
        sa.ForeignKeyConstraint(
            ["import_run_id"],
            ["import_run.id"],
            name=op.f("fk_provincia_import_run_id_import_run"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["region_code"], ["region.code"], name=op.f("fk_provincia_region_code_region"), ondelete="RESTRICT"
        ),
        sa.PrimaryKeyConstraint("code", name=op.f("pk_provincia")),
    )
    op.create_index(op.f("ix_provincia_import_run_id"), "provincia", ["import_run_id"], unique=False)
    op.create_index(op.f("ix_provincia_name_key"), "provincia", ["name_key"], unique=False)
    op.create_index(op.f("ix_provincia_region_code"), "provincia", ["region_code"], unique=False)


def downgrade() -> None:
    op.drop_index(op.f("ix_provincia_region_code"), table_name="provincia")
    op.drop_index(op.f("ix_provincia_name_key"), table_name="provincia")
    op.drop_index(op.f("ix_provincia_import_run_id"), table_name="provincia")
    op.drop_table("provincia")
