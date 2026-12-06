"""HIF-100: a project may only be folded into a root (one hop), enforced by a deferred composite FK (design §5.4)

Revision ID: 0009
Revises: 0008
Create Date: 2026-12-06
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0009"
down_revision: str | None = "0008"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # No chain can exist yet: no code has folded a project (merged_into_id is insert-only in the
    # repository and ProjectWriter is new), so the new FK validates every existing row.
    op.add_column(
        "project",
        sa.Column("is_root", sa.Boolean(), sa.Computed("merged_into_id IS NULL", persisted=True), nullable=False),
    )
    op.add_column(
        "project",
        sa.Column(
            "merge_target_root",
            sa.Boolean(),
            sa.Computed("CASE WHEN merged_into_id IS NOT NULL THEN true END", persisted=True),
            nullable=True,
        ),
    )
    op.create_unique_constraint(op.f("uq_project_id_is_root"), "project", ["id", "is_root"])
    op.create_foreign_key(
        "fk_project_merged_into_a_root",
        "project",
        "project",
        ["merged_into_id", "merge_target_root"],
        ["id", "is_root"],
        initially="DEFERRED",
        deferrable=True,
    )


def downgrade() -> None:
    op.drop_constraint("fk_project_merged_into_a_root", "project", type_="foreignkey")
    op.drop_constraint(op.f("uq_project_id_is_root"), "project", type_="unique")
    op.drop_column("project", "merge_target_root")
    op.drop_column("project", "is_root")
