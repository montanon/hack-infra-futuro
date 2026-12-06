"""HIF-65: S6 benchmark and gold tables (design §5.9)

Benchmark cases, versioned gold sets, items and links; checkers, runs, attempts (lease and retry state) and
pinned inputs (D10); findings, scores and finding matches. Additive: no existing table changes.

Revision ID: 0018
Revises: 0017
Create Date: 2026-12-06 06:24:24.881205
"""

from collections.abc import Sequence

import sqlalchemy as sa
import sqlmodel  # SQLModel tables render their strings as sqlmodel.sql.sqltypes.AutoString
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0018"
down_revision: str | None = "0017"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "checker",
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("id", sa.BigInteger(), nullable=False),
        sa.Column("slug", sqlmodel.sql.sqltypes.AutoString(length=60), nullable=False),
        sa.Column("version", sqlmodel.sql.sqltypes.AutoString(length=40), nullable=False),
        sa.Column("description", sqlmodel.sql.sqltypes.AutoString(), nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_checker")),
        sa.UniqueConstraint("slug", "version", name=op.f("uq_checker_slug_version")),
    )
    op.create_table(
        "benchmark_case",
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("id", sa.BigInteger(), nullable=False),
        sa.Column("slug", sqlmodel.sql.sqltypes.AutoString(length=60), nullable=False),
        sa.Column("expediente_id", sa.BigInteger(), nullable=False),
        sa.Column("title", sqlmodel.sql.sqltypes.AutoString(), nullable=False),
        sa.Column("role", sqlmodel.sql.sqltypes.AutoString(length=20), nullable=False),
        sa.CheckConstraint("role IN ('positive', 'negative', 'process_path')", name=op.f("ck_benchmark_case_role")),
        sa.ForeignKeyConstraint(
            ["expediente_id"],
            ["expediente.id"],
            name=op.f("fk_benchmark_case_expediente_id_expediente"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_benchmark_case")),
        sa.UniqueConstraint("slug", name=op.f("uq_benchmark_case_slug")),
    )
    op.create_index(op.f("ix_benchmark_case_expediente_id"), "benchmark_case", ["expediente_id"], unique=False)
    op.create_table(
        "checker_run",
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("id", sa.BigInteger(), nullable=False),
        sa.Column("checker_id", sa.BigInteger(), nullable=False),
        sa.Column("expediente_id", sa.BigInteger(), nullable=False),
        sa.Column("case_id", sa.BigInteger(), nullable=True),
        sa.Column("model", sqlmodel.sql.sqltypes.AutoString(length=100), nullable=False),
        sa.Column("params", postgresql.JSONB(astext_type=sa.Text()), server_default="{}", nullable=False),
        sa.Column("status", sqlmodel.sql.sqltypes.AutoString(length=10), server_default="queued", nullable=False),
        sa.Column("findings_sha256", sqlmodel.sql.sqltypes.AutoString(length=64), nullable=True),
        sa.Column("cost_usd", sa.Numeric(precision=12, scale=4), server_default="0", nullable=False),
        sa.Column("tokens_in", sa.BigInteger(), server_default="0", nullable=False),
        sa.Column("tokens_out", sa.BigInteger(), server_default="0", nullable=False),
        sa.CheckConstraint(
            "(status = 'succeeded') = (findings_sha256 IS NOT NULL)", name=op.f("ck_checker_run_findings_iff_succeeded")
        ),
        sa.CheckConstraint("findings_sha256 ~ '^[0-9a-f]{64}$'", name=op.f("ck_checker_run_findings_sha256_hex")),
        sa.CheckConstraint(
            "status IN ('queued', 'running', 'succeeded', 'failed')", name=op.f("ck_checker_run_status")
        ),
        sa.CheckConstraint("cost_usd >= 0", name=op.f("ck_checker_run_cost_usd_non_negative")),
        sa.CheckConstraint("tokens_in >= 0", name=op.f("ck_checker_run_tokens_in_non_negative")),
        sa.CheckConstraint("tokens_out >= 0", name=op.f("ck_checker_run_tokens_out_non_negative")),
        sa.ForeignKeyConstraint(
            ["case_id"], ["seia_case.id"], name=op.f("fk_checker_run_case_id_seia_case"), ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(
            ["checker_id"], ["checker.id"], name=op.f("fk_checker_run_checker_id_checker"), ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(
            ["expediente_id"],
            ["expediente.id"],
            name=op.f("fk_checker_run_expediente_id_expediente"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_checker_run")),
    )
    op.create_index(op.f("ix_checker_run_case_id"), "checker_run", ["case_id"], unique=False)
    op.create_index(op.f("ix_checker_run_checker_id"), "checker_run", ["checker_id"], unique=False)
    op.create_index(
        op.f("ix_checker_run_expediente_id_created_at"), "checker_run", ["expediente_id", "created_at"], unique=False
    )
    op.create_table(
        "gold_set",
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("id", sa.BigInteger(), nullable=False),
        sa.Column("slug", sqlmodel.sql.sqltypes.AutoString(length=60), nullable=False),
        sa.Column("version", sa.SmallInteger(), nullable=False),
        sa.Column("benchmark_case_id", sa.BigInteger(), nullable=False),
        sa.Column("task", sqlmodel.sql.sqltypes.AutoString(length=30), nullable=False),
        sa.Column("source_path", sqlmodel.sql.sqltypes.AutoString(), nullable=False),
        sa.Column("source_sha256", sqlmodel.sql.sqltypes.AutoString(length=64), nullable=False),
        sa.Column("data_source_id", sa.BigInteger(), nullable=False),
        sa.CheckConstraint("source_sha256 ~ '^[0-9a-f]{64}$'", name=op.f("ck_gold_set_source_sha256_hex")),
        sa.CheckConstraint(
            "task IN ('detectability', 'attribution', 'attribution_items', 'adenda_answer', 'round2_thread')",
            name=op.f("ck_gold_set_task"),
        ),
        sa.CheckConstraint("version >= 1", name=op.f("ck_gold_set_version_positive")),
        sa.ForeignKeyConstraint(
            ["benchmark_case_id"],
            ["benchmark_case.id"],
            name=op.f("fk_gold_set_benchmark_case_id_benchmark_case"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["data_source_id"],
            ["data_source.id"],
            name=op.f("fk_gold_set_data_source_id_data_source"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_gold_set")),
        sa.UniqueConstraint("slug", "version", name=op.f("uq_gold_set_slug_version")),
    )
    op.create_index(op.f("ix_gold_set_benchmark_case_id"), "gold_set", ["benchmark_case_id"], unique=False)
    op.create_index(op.f("ix_gold_set_data_source_id"), "gold_set", ["data_source_id"], unique=False)
    op.create_table(
        "checker_run_attempt",
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("id", sa.BigInteger(), nullable=False),
        sa.Column("checker_run_id", sa.BigInteger(), nullable=False),
        sa.Column("attempt_no", sa.SmallInteger(), nullable=False),
        sa.Column("lease_until", sa.DateTime(timezone=True), nullable=False),
        sa.Column("tokens_in", sa.BigInteger(), server_default="0", nullable=False),
        sa.Column("tokens_out", sa.BigInteger(), server_default="0", nullable=False),
        sa.Column("checkpoint", postgresql.JSONB(astext_type=sa.Text()), server_default="{}", nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("finished_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("error", sa.Text(), nullable=True),
        sa.CheckConstraint("attempt_no >= 1", name=op.f("ck_checker_run_attempt_attempt_no_positive")),
        sa.CheckConstraint(
            "error IS NULL OR finished_at IS NOT NULL", name=op.f("ck_checker_run_attempt_error_only_when_finished")
        ),
        sa.CheckConstraint(
            "finished_at IS NULL OR finished_at >= started_at", name=op.f("ck_checker_run_attempt_finished_after_start")
        ),
        sa.CheckConstraint("lease_until > started_at", name=op.f("ck_checker_run_attempt_lease_after_start")),
        sa.CheckConstraint("tokens_in >= 0", name=op.f("ck_checker_run_attempt_tokens_in_non_negative")),
        sa.CheckConstraint("tokens_out >= 0", name=op.f("ck_checker_run_attempt_tokens_out_non_negative")),
        sa.ForeignKeyConstraint(
            ["checker_run_id"],
            ["checker_run.id"],
            name=op.f("fk_checker_run_attempt_checker_run_id_checker_run"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_checker_run_attempt")),
        sa.UniqueConstraint(
            "checker_run_id", "attempt_no", name=op.f("uq_checker_run_attempt_checker_run_id_attempt_no")
        ),
    )
    op.create_index(
        "uq_checker_run_attempt_unfinished",
        "checker_run_attempt",
        ["checker_run_id"],
        unique=True,
        postgresql_where=sa.text("finished_at IS NULL"),
    )
    op.create_table(
        "finding",
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("id", sa.BigInteger(), nullable=False),
        sa.Column("checker_run_id", sa.BigInteger(), nullable=False),
        sa.Column("finding_key", sqlmodel.sql.sqltypes.AutoString(length=40), nullable=False),
        sa.Column("refs", postgresql.ARRAY(sa.Text()), server_default="{}", nullable=False),
        sa.Column("summary", sa.Text(), nullable=False),
        sa.Column("kind", sqlmodel.sql.sqltypes.AutoString(length=30), nullable=False),
        sa.Column("chapter_no", sqlmodel.sql.sqltypes.AutoString(length=10), nullable=False),
        sa.Column("attributes", postgresql.JSONB(astext_type=sa.Text()), server_default="{}", nullable=False),
        sa.CheckConstraint(
            "array_position(refs, NULL) IS NULL AND NOT ('' = ANY(refs))", name=op.f("ck_finding_refs_non_empty")
        ),
        sa.CheckConstraint("chapter_no <> ''", name=op.f("ck_finding_chapter_no_non_empty")),
        sa.CheckConstraint(
            "kind IN ('missing_mandatory', 'cross_chapter_mismatch', 'internal_contradiction', 'unanswered_request', 'other')",
            name=op.f("ck_finding_kind"),
        ),
        sa.CheckConstraint("cardinality(refs) BETWEEN 1 AND 5", name=op.f("ck_finding_refs_count")),
        sa.ForeignKeyConstraint(
            ["checker_run_id"],
            ["checker_run.id"],
            name=op.f("fk_finding_checker_run_id_checker_run"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_finding")),
        sa.UniqueConstraint("checker_run_id", "finding_key", name=op.f("uq_finding_checker_run_id_finding_key")),
        sa.UniqueConstraint("id", "checker_run_id", name=op.f("uq_finding_id_checker_run_id")),
    )
    op.create_index(
        op.f("ix_finding_checker_run_id_chapter_no"), "finding", ["checker_run_id", "chapter_no"], unique=False
    )
    op.create_table(
        "run_score",
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("id", sa.BigInteger(), nullable=False),
        sa.Column("checker_run_id", sa.BigInteger(), nullable=False),
        sa.Column("gold_set_id", sa.BigInteger(), nullable=False),
        sa.Column("scorer_version", sqlmodel.sql.sqltypes.AutoString(length=40), nullable=False),
        sa.Column("gold_total", sa.Integer(), nullable=False),
        sa.Column("caught", sa.Integer(), nullable=False),
        sa.Column("noise", sa.Integer(), nullable=False),
        sa.Column("total_findings", sa.Integer(), nullable=False),
        sa.Column("scored_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.CheckConstraint("caught <= gold_total", name=op.f("ck_run_score_caught_within_gold")),
        sa.CheckConstraint("caught >= 0", name=op.f("ck_run_score_caught_non_negative")),
        sa.CheckConstraint("gold_total >= 0", name=op.f("ck_run_score_gold_total_non_negative")),
        sa.CheckConstraint("noise <= total_findings", name=op.f("ck_run_score_noise_within_findings")),
        sa.CheckConstraint("noise >= 0", name=op.f("ck_run_score_noise_non_negative")),
        sa.CheckConstraint("total_findings >= 0", name=op.f("ck_run_score_total_findings_non_negative")),
        sa.ForeignKeyConstraint(
            ["checker_run_id"],
            ["checker_run.id"],
            name=op.f("fk_run_score_checker_run_id_checker_run"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["gold_set_id"], ["gold_set.id"], name=op.f("fk_run_score_gold_set_id_gold_set"), ondelete="RESTRICT"
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_run_score")),
        sa.UniqueConstraint(
            "checker_run_id",
            "gold_set_id",
            "scorer_version",
            name=op.f("uq_run_score_checker_run_id_gold_set_id_scorer_version"),
        ),
        sa.UniqueConstraint(
            "id", "checker_run_id", "gold_set_id", name=op.f("uq_run_score_id_checker_run_id_gold_set_id")
        ),
    )
    op.create_index(op.f("ix_run_score_gold_set_id"), "run_score", ["gold_set_id"], unique=False)
    op.create_table(
        "checker_run_input",
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("checker_run_id", sa.BigInteger(), nullable=False),
        sa.Column("document_file_id", sa.BigInteger(), nullable=False),
        sa.Column("blob_id", sa.BigInteger(), nullable=False),
        sa.Column("parse_run_id", sa.BigInteger(), nullable=False),
        sa.ForeignKeyConstraint(
            ["checker_run_id"],
            ["checker_run.id"],
            name=op.f("fk_checker_run_input_checker_run_id_checker_run"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["document_file_id", "blob_id"],
            ["document_file.id", "document_file.blob_id"],
            name=op.f("fk_checker_run_input_document_file_id_document_file"),
        ),
        sa.ForeignKeyConstraint(
            ["parse_run_id", "blob_id"],
            ["parse_run.id", "parse_run.blob_id"],
            name=op.f("fk_checker_run_input_parse_run_id_parse_run"),
        ),
        sa.PrimaryKeyConstraint("checker_run_id", "document_file_id", name=op.f("pk_checker_run_input")),
    )
    op.create_index(op.f("ix_checker_run_input_blob_id"), "checker_run_input", ["blob_id"], unique=False)
    op.create_index(
        op.f("ix_checker_run_input_document_file_id"), "checker_run_input", ["document_file_id"], unique=False
    )
    op.create_index(op.f("ix_checker_run_input_parse_run_id"), "checker_run_input", ["parse_run_id"], unique=False)
    op.create_table(
        "gold_item",
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("id", sa.BigInteger(), nullable=False),
        sa.Column("gold_set_id", sa.BigInteger(), nullable=False),
        sa.Column("item_key", sqlmodel.sql.sqltypes.AutoString(length=40), nullable=False),
        sa.Column("observation_id", sa.BigInteger(), nullable=True),
        sa.Column("chapter_no", sqlmodel.sql.sqltypes.AutoString(length=10), nullable=False),
        sa.Column("label", sqlmodel.sql.sqltypes.AutoString(length=40), nullable=False),
        sa.Column("kind", sqlmodel.sql.sqltypes.AutoString(length=30), nullable=True),
        sa.Column("evidence_refs", postgresql.ARRAY(sa.Text()), server_default="{}", nullable=False),
        sa.Column("confidence", sqlmodel.sql.sqltypes.AutoString(length=10), nullable=False),
        sa.Column("passes", sqlmodel.sql.sqltypes.AutoString(length=12), nullable=False),
        sa.Column("attributes", postgresql.JSONB(astext_type=sa.Text()), server_default="{}", nullable=False),
        sa.CheckConstraint(
            "(label = 'pre_filing_detectable') = (kind IS NOT NULL)", name=op.f("ck_gold_item_kind_iff_detectable")
        ),
        sa.CheckConstraint("chapter_no <> ''", name=op.f("ck_gold_item_chapter_no_non_empty")),
        sa.CheckConstraint("confidence IN ('high', 'medium', 'low')", name=op.f("ck_gold_item_confidence")),
        sa.CheckConstraint(
            "kind IN ('missing_mandatory', 'cross_chapter_mismatch', 'internal_contradiction', 'unanswered_request', 'other')",
            name=op.f("ck_gold_item_kind"),
        ),
        sa.CheckConstraint("passes IN ('agreed', 'adjudicated')", name=op.f("ck_gold_item_passes")),
        sa.ForeignKeyConstraint(
            ["gold_set_id"], ["gold_set.id"], name=op.f("fk_gold_item_gold_set_id_gold_set"), ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(
            ["observation_id"],
            ["observation.id"],
            name=op.f("fk_gold_item_observation_id_observation"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_gold_item")),
        sa.UniqueConstraint("gold_set_id", "item_key", name=op.f("uq_gold_item_gold_set_id_item_key")),
        sa.UniqueConstraint("id", "gold_set_id", name=op.f("uq_gold_item_id_gold_set_id")),
    )
    op.create_index(op.f("ix_gold_item_observation_id"), "gold_item", ["observation_id"], unique=False)
    op.create_table(
        "finding_match",
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("id", sa.BigInteger(), nullable=False),
        sa.Column("run_score_id", sa.BigInteger(), nullable=False),
        sa.Column("checker_run_id", sa.BigInteger(), nullable=False),
        sa.Column("gold_set_id", sa.BigInteger(), nullable=False),
        sa.Column("finding_id", sa.BigInteger(), nullable=False),
        sa.Column("gold_item_id", sa.BigInteger(), nullable=False),
        sa.Column("strength", sa.SmallInteger(), nullable=False),
        sa.Column("credited", sa.Boolean(), nullable=False),
        sa.CheckConstraint("strength BETWEEN 1 AND 3", name=op.f("ck_finding_match_strength_range")),
        sa.ForeignKeyConstraint(
            ["finding_id", "checker_run_id"],
            ["finding.id", "finding.checker_run_id"],
            name=op.f("fk_finding_match_finding_id_finding"),
        ),
        sa.ForeignKeyConstraint(
            ["gold_item_id", "gold_set_id"],
            ["gold_item.id", "gold_item.gold_set_id"],
            name=op.f("fk_finding_match_gold_item_id_gold_item"),
        ),
        sa.ForeignKeyConstraint(
            ["run_score_id", "checker_run_id", "gold_set_id"],
            ["run_score.id", "run_score.checker_run_id", "run_score.gold_set_id"],
            name=op.f("fk_finding_match_run_score_id_run_score"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_finding_match")),
        sa.UniqueConstraint("run_score_id", "finding_id", name=op.f("uq_finding_match_run_score_id_finding_id")),
    )
    op.create_index(op.f("ix_finding_match_finding_id"), "finding_match", ["finding_id"], unique=False)
    op.create_index(op.f("ix_finding_match_gold_item_id"), "finding_match", ["gold_item_id"], unique=False)
    op.create_table(
        "gold_link",
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("id", sa.BigInteger(), nullable=False),
        sa.Column("gold_item_id", sa.BigInteger(), nullable=False),
        sa.Column("relation", sqlmodel.sql.sqltypes.AutoString(length=30), nullable=False),
        sa.Column("target_type", sqlmodel.sql.sqltypes.AutoString(length=20), nullable=False),
        sa.Column("target_key", sqlmodel.sql.sqltypes.AutoString(length=60), nullable=False),
        sa.Column("strength", sqlmodel.sql.sqltypes.AutoString(length=10), nullable=False),
        sa.CheckConstraint(
            "relation IN ('attributed_to', 'parent_observation', 'answered_by', 'matches_observation')",
            name=op.f("ck_gold_link_relation"),
        ),
        sa.CheckConstraint("strength IN ('exact', 'partial')", name=op.f("ck_gold_link_strength")),
        sa.CheckConstraint(
            "target_type IN ('organization', 'observation', 'document', 'gold_item')",
            name=op.f("ck_gold_link_target_type"),
        ),
        sa.ForeignKeyConstraint(
            ["gold_item_id"], ["gold_item.id"], name=op.f("fk_gold_link_gold_item_id_gold_item"), ondelete="RESTRICT"
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_gold_link")),
        sa.UniqueConstraint(
            "gold_item_id",
            "relation",
            "target_type",
            "target_key",
            name=op.f("uq_gold_link_gold_item_id_relation_target_type_target_key"),
        ),
    )


def downgrade() -> None:
    # drop_table drops each table's indexes with it
    op.drop_table("gold_link")
    op.drop_table("finding_match")
    op.drop_table("gold_item")
    op.drop_table("checker_run_input")
    op.drop_table("run_score")
    op.drop_table("finding")
    op.drop_table("checker_run_attempt")
    op.drop_table("gold_set")
    op.drop_table("checker_run")
    op.drop_table("benchmark_case")
    op.drop_table("checker")
