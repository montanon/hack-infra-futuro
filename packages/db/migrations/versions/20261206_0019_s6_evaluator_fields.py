"""HIF-233: the S6 fields the SEIA evaluator needs (design §5.9)

A checker run belongs to exactly one owner, an expediente or a project not yet filed; it may be cancelled,
has a token budget (3,000,000 by default) and a summary. An attempt records its lease owner, and its error is
one of the evaluator's codes. Each model response is a ``model_response`` row under its ``response_id``.
No code writes ``checker_run_attempt`` before HIF-223, so the NOT NULL ``lease_owner`` and the error CHECK
need no backfill.

Revision ID: 0019
Revises: 0018
Create Date: 2026-12-06 07:36:09.362410

"""

from collections.abc import Sequence

import sqlalchemy as sa
import sqlmodel  # SQLModel tables render their strings as sqlmodel.sql.sqltypes.AutoString
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0019"
down_revision: str | None = "0018"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

RUN_STATUSES_0018 = "status IN ('queued', 'running', 'succeeded', 'failed')"
RUN_STATUSES = "status IN ('queued', 'running', 'succeeded', 'failed', 'cancelled')"
ATTEMPT_ERRORS = (
    "error IN ('budget_exceeded', 'run_timeout', 'invalid_output', 'model_unavailable', 'lease_expired',"
    " 'input_unavailable', 'internal_error', 'released', 'cancelled')"
)


def upgrade() -> None:
    op.add_column("checker_run", sa.Column("project_id", sa.BigInteger(), nullable=True))
    op.add_column("checker_run", sa.Column("token_budget", sa.BigInteger(), server_default="3000000", nullable=False))
    op.add_column("checker_run", sa.Column("summary", sa.Text(), nullable=True))
    op.alter_column("checker_run", "expediente_id", existing_type=sa.BigInteger(), nullable=True)
    op.create_foreign_key(
        op.f("fk_checker_run_project_id_project"),
        "checker_run",
        "project",
        ["project_id"],
        ["id"],
        ondelete="RESTRICT",
    )
    op.create_index(
        op.f("ix_checker_run_project_id_created_at"), "checker_run", ["project_id", "created_at"], unique=False
    )
    op.create_check_constraint(
        op.f("ck_checker_run_one_owner"), "checker_run", "num_nonnulls(project_id, expediente_id) = 1"
    )
    op.create_check_constraint(op.f("ck_checker_run_token_budget_positive"), "checker_run", "token_budget > 0")
    op.drop_constraint(op.f("ck_checker_run_status"), "checker_run", type_="check")
    op.create_check_constraint(op.f("ck_checker_run_status"), "checker_run", RUN_STATUSES)

    op.add_column(
        "checker_run_attempt", sa.Column("lease_owner", sqlmodel.sql.sqltypes.AutoString(length=100), nullable=False)
    )
    op.create_check_constraint(
        op.f("ck_checker_run_attempt_lease_owner_non_empty"), "checker_run_attempt", "lease_owner <> ''"
    )
    op.create_check_constraint(op.f("ck_checker_run_attempt_error"), "checker_run_attempt", ATTEMPT_ERRORS)

    op.create_table(
        "model_response",
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("id", sa.BigInteger(), nullable=False),
        sa.Column("checker_run_attempt_id", sa.BigInteger(), nullable=False),
        sa.Column("response_id", sqlmodel.sql.sqltypes.AutoString(length=100), nullable=False),
        sa.Column("status", sqlmodel.sql.sqltypes.AutoString(length=12), server_default="queued", nullable=False),
        sa.Column("tokens_in", sa.BigInteger(), server_default="0", nullable=False),
        sa.Column("tokens_out", sa.BigInteger(), server_default="0", nullable=False),
        sa.Column("history", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("response", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.CheckConstraint(
            "(status = 'completed') = (response IS NOT NULL)", name=op.f("ck_model_response_response_iff_completed")
        ),
        sa.CheckConstraint("response_id <> ''", name=op.f("ck_model_response_response_id_non_empty")),
        sa.CheckConstraint(
            "status IN ('queued', 'in_progress', 'completed', 'failed', 'cancelled', 'incomplete')",
            name=op.f("ck_model_response_status"),
        ),
        sa.CheckConstraint("tokens_in >= 0", name=op.f("ck_model_response_tokens_in_non_negative")),
        sa.CheckConstraint("tokens_out >= 0", name=op.f("ck_model_response_tokens_out_non_negative")),
        sa.ForeignKeyConstraint(
            ["checker_run_attempt_id"],
            ["checker_run_attempt.id"],
            name=op.f("fk_model_response_checker_run_attempt_id_checker_run_attempt"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_model_response")),
        sa.UniqueConstraint("response_id", name=op.f("uq_model_response_response_id")),
    )
    op.create_index(
        op.f("ix_model_response_checker_run_attempt_id"), "model_response", ["checker_run_attempt_id"], unique=False
    )


def downgrade() -> None:
    bind = op.get_bind()
    if bind.execute(sa.text("SELECT EXISTS (SELECT 1 FROM checker_run WHERE expediente_id IS NULL)")).scalar():
        raise RuntimeError("checker runs owned by a project have no expediente under 0018: delete them first")
    if bind.execute(sa.text("SELECT EXISTS (SELECT 1 FROM checker_run WHERE status = 'cancelled')")).scalar():
        raise RuntimeError("0018 has no 'cancelled' status: settle the cancelled checker runs first")
    op.drop_index(op.f("ix_model_response_checker_run_attempt_id"), table_name="model_response")
    op.drop_table("model_response")

    op.drop_constraint(op.f("ck_checker_run_attempt_error"), "checker_run_attempt", type_="check")
    op.drop_constraint(op.f("ck_checker_run_attempt_lease_owner_non_empty"), "checker_run_attempt", type_="check")
    op.drop_column("checker_run_attempt", "lease_owner")

    op.drop_constraint(op.f("ck_checker_run_status"), "checker_run", type_="check")
    op.create_check_constraint(op.f("ck_checker_run_status"), "checker_run", RUN_STATUSES_0018)
    op.drop_constraint(op.f("ck_checker_run_token_budget_positive"), "checker_run", type_="check")
    op.drop_constraint(op.f("ck_checker_run_one_owner"), "checker_run", type_="check")
    op.drop_index(op.f("ix_checker_run_project_id_created_at"), table_name="checker_run")
    op.drop_constraint(op.f("fk_checker_run_project_id_project"), "checker_run", type_="foreignkey")
    op.alter_column("checker_run", "expediente_id", existing_type=sa.BigInteger(), nullable=False)
    op.drop_column("checker_run", "summary")
    op.drop_column("checker_run", "token_budget")
    op.drop_column("checker_run", "project_id")
