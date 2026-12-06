"""HIF-144: an expediente's point can be graded offshore (HIF-70's territory rule)

Revision ID: 0014
Revises: 0013
Create Date: 2026-12-06
"""

from collections.abc import Sequence

from alembic import op

revision: str = "0014"
down_revision: str | None = "0013"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.drop_constraint(op.f("ck_expediente_location_quality"), "expediente", type_="check")
    op.create_check_constraint(
        op.f("ck_expediente_location_quality"),
        "expediente",
        "location_quality IN ('surveyed', 'placeholder', 'missing', 'offshore')",
    )


def downgrade() -> None:
    # An offshore point was surveyed before this grade existed.
    op.execute("UPDATE expediente SET location_quality = 'surveyed' WHERE location_quality = 'offshore'")
    op.drop_constraint(op.f("ck_expediente_location_quality"), "expediente", type_="check")
    op.create_check_constraint(
        op.f("ck_expediente_location_quality"),
        "expediente",
        "location_quality IN ('surveyed', 'placeholder', 'missing')",
    )
