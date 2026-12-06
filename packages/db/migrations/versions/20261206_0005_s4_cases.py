"""S4 (HIF-62): cases and their event history, runs of the Lean kernel (design §5.5, ADR-0018, ADR-0020)

Revision ID: 0005
Revises: 0004
Create Date: 2026-12-06
"""

from collections.abc import Sequence

import sqlalchemy as sa
import sqlmodel  # SQLModel tables render their strings as sqlmodel.sql.sqltypes.AutoString
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0005"
down_revision: str | None = "0004"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "seia_case",
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("id", sa.BigInteger(), nullable=False),
        sa.Column("expediente_id", sa.BigInteger(), nullable=True),
        sa.Column("project_id", sa.BigInteger(), nullable=True),
        sa.Column("mode", sqlmodel.sql.sqltypes.AutoString(length=12), nullable=False),
        sa.Column("current", sa.Boolean(), server_default="false", nullable=False),
        sa.Column("state", sa.Text(), nullable=False),
        sa.Column("facts", postgresql.ARRAY(sa.Text()), server_default="{}", nullable=False),
        sa.Column("version", sa.Integer(), server_default="0", nullable=False),
        sa.Column("kernel_sha256", sqlmodel.sql.sqltypes.AutoString(length=64), nullable=False),
        sa.Column("opened_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("state_since", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.CheckConstraint(
            "expediente_id IS NOT NULL OR mode = 'simulation'", name=op.f("ck_seia_case_expediente_unless_simulation")
        ),
        sa.CheckConstraint("kernel_sha256 ~ '^[0-9a-f]{64}$'", name=op.f("ck_seia_case_kernel_sha256_hex")),
        sa.CheckConstraint("mode IN ('replay', 'live', 'simulation')", name=op.f("ck_seia_case_mode")),
        sa.CheckConstraint("num_nonnulls(expediente_id, project_id) = 1", name=op.f("ck_seia_case_one_owner")),
        sa.CheckConstraint("version >= 0", name=op.f("ck_seia_case_version_non_negative")),
        sa.ForeignKeyConstraint(
            ["expediente_id"],
            ["expediente.id"],
            name=op.f("fk_seia_case_expediente_id_expediente"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["project_id"], ["project.id"], name=op.f("fk_seia_case_project_id_project"), ondelete="RESTRICT"
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_seia_case")),
    )
    op.create_index(op.f("ix_seia_case_expediente_id"), "seia_case", ["expediente_id"], unique=False)
    op.create_index(op.f("ix_seia_case_project_id"), "seia_case", ["project_id"], unique=False)
    op.create_index(op.f("ix_seia_case_state"), "seia_case", ["state"], unique=False)
    op.create_index(
        "uq_seia_case_current_expediente",
        "seia_case",
        ["expediente_id"],
        unique=True,
        postgresql_where=sa.text("current IS true"),
    )
    op.create_table(
        "case_event",
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("id", sa.BigInteger(), nullable=False),
        sa.Column("case_id", sa.BigInteger(), nullable=False),
        sa.Column("seq", sa.Integer(), nullable=False),
        sa.Column("kind", sqlmodel.sql.sqltypes.AutoString(length=12), nullable=False),
        sa.Column("event", sa.Text(), nullable=True),
        sa.Column("actor", sa.Text(), nullable=True),
        sa.Column("from_state", sa.Text(), nullable=False),
        sa.Column("to_state", sa.Text(), nullable=True),
        sa.Column("guards", postgresql.ARRAY(sa.Text()), server_default="{}", nullable=False),
        sa.Column("inferred", sa.Boolean(), server_default="false", nullable=False),
        sa.Column("legal_source", sqlmodel.sql.sqltypes.AutoString(), nullable=True),
        sa.Column("rejection_reason", sqlmodel.sql.sqltypes.AutoString(), nullable=True),
        sa.Column("kernel_sha256", sqlmodel.sql.sqltypes.AutoString(length=64), nullable=False),
        sa.Column("party_id", sa.BigInteger(), nullable=True),
        sa.Column("document_id", sa.BigInteger(), nullable=True),
        sa.Column("occurred_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("recorded_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("idempotency_key", sqlmodel.sql.sqltypes.AutoString(length=200), nullable=False),
        sa.CheckConstraint(
            "(actor IS NULL) = (kind = 'assumption')", name=op.f("ck_case_event_actor_unless_assumption")
        ),
        sa.CheckConstraint(
            "(event IS NULL) = (kind = 'assumption')", name=op.f("ck_case_event_event_unless_assumption")
        ),
        sa.CheckConstraint(
            "(rejection_reason IS NOT NULL) = (kind = 'rejection')", name=op.f("ck_case_event_reason_iff_rejection")
        ),
        sa.CheckConstraint(
            "(to_state IS NULL) = (kind = 'rejection')", name=op.f("ck_case_event_to_state_unless_rejection")
        ),
        sa.CheckConstraint("NOT inferred OR kind = 'step'", name=op.f("ck_case_event_inferred_only_steps")),
        sa.CheckConstraint("kernel_sha256 ~ '^[0-9a-f]{64}$'", name=op.f("ck_case_event_kernel_sha256_hex")),
        sa.CheckConstraint("kind IN ('step', 'rejection', 'assumption')", name=op.f("ck_case_event_kind")),
        sa.CheckConstraint(
            "legal_source IS NOT NULL OR kind = 'rejection'", name=op.f("ck_case_event_legal_source_unless_rejection")
        ),
        sa.CheckConstraint("seq >= 1", name=op.f("ck_case_event_seq_positive")),
        sa.ForeignKeyConstraint(
            ["case_id"], ["seia_case.id"], name=op.f("fk_case_event_case_id_seia_case"), ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(
            ["document_id"], ["document.id"], name=op.f("fk_case_event_document_id_document"), ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(
            ["party_id"], ["party.id"], name=op.f("fk_case_event_party_id_party"), ondelete="RESTRICT"
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_case_event")),
        sa.UniqueConstraint("case_id", "idempotency_key", name=op.f("uq_case_event_case_id_idempotency_key")),
        sa.UniqueConstraint("case_id", "seq", name=op.f("uq_case_event_case_id_seq")),
    )
    op.create_index(op.f("ix_case_event_case_id"), "case_event", ["case_id"], unique=False)
    op.create_index(op.f("ix_case_event_document_id"), "case_event", ["document_id"], unique=False)
    op.create_index(op.f("ix_case_event_party_id"), "case_event", ["party_id"], unique=False)


def downgrade() -> None:
    op.drop_index(op.f("ix_case_event_party_id"), table_name="case_event")
    op.drop_index(op.f("ix_case_event_document_id"), table_name="case_event")
    op.drop_index(op.f("ix_case_event_case_id"), table_name="case_event")
    op.drop_table("case_event")
    op.drop_index(
        "uq_seia_case_current_expediente", table_name="seia_case", postgresql_where=sa.text("current IS true")
    )
    op.drop_index(op.f("ix_seia_case_state"), table_name="seia_case")
    op.drop_index(op.f("ix_seia_case_project_id"), table_name="seia_case")
    op.drop_index(op.f("ix_seia_case_expediente_id"), table_name="seia_case")
    op.drop_table("seia_case")
