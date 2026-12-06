"""S7 (HIF-66): participation, decisions and proceedings: what the documents say (design §5.8, ADR-0020)

Revision ID: 0008
Revises: 0007
Create Date: 2026-12-06
"""

from collections.abc import Sequence

import sqlalchemy as sa
import sqlmodel  # SQLModel tables render their strings as sqlmodel.sql.sqltypes.AutoString
from alembic import op

revision: str = "0008"
down_revision: str | None = "0007"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "participation_process",
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("id", sa.BigInteger(), nullable=False),
        sa.Column("expediente_id", sa.BigInteger(), nullable=False),
        sa.Column("kind", sqlmodel.sql.sqltypes.AutoString(length=30), nullable=False),
        sa.Column("round", sa.SmallInteger(), nullable=True),
        sa.Column("opens_on", sa.Date(), nullable=True),
        sa.Column("closes_on", sa.Date(), nullable=True),
        sa.Column("ordered_by_document_id", sa.BigInteger(), nullable=True),
        sa.Column("content_sha256", sqlmodel.sql.sqltypes.AutoString(length=64), nullable=True),
        sa.Column("import_run_id", sa.BigInteger(), nullable=True),
        sa.CheckConstraint(
            "kind IN ('pac', 'pac_new_round', 'pcpi', 'pcpi_new_round', 'indigenous_meetings')",
            name=op.f("ck_participation_process_kind"),
        ),
        sa.CheckConstraint(
            "closes_on IS NULL OR opens_on IS NULL OR closes_on >= opens_on",
            name=op.f("ck_participation_process_closes_after_opens"),
        ),
        sa.CheckConstraint("round IS NULL OR round >= 1", name=op.f("ck_participation_process_round_positive")),
        sa.ForeignKeyConstraint(
            ["expediente_id"],
            ["expediente.id"],
            name=op.f("fk_participation_process_expediente_id_expediente"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["import_run_id"],
            ["import_run.id"],
            name=op.f("fk_participation_process_import_run_id_import_run"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["ordered_by_document_id"],
            ["document.id"],
            name=op.f("fk_participation_process_ordered_by_document_id_document"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_participation_process")),
        sa.UniqueConstraint(
            "expediente_id",
            "kind",
            "round",
            name=op.f("uq_participation_process_expediente_id_kind_round"),
            postgresql_nulls_not_distinct=True,
        ),
    )
    op.create_index(
        op.f("ix_participation_process_expediente_id"), "participation_process", ["expediente_id"], unique=False
    )
    op.create_index(
        op.f("ix_participation_process_import_run_id"), "participation_process", ["import_run_id"], unique=False
    )
    op.create_index(
        op.f("ix_participation_process_ordered_by_document_id"),
        "participation_process",
        ["ordered_by_document_id"],
        unique=False,
    )
    op.create_table(
        "proceeding",
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("id", sa.BigInteger(), nullable=False),
        sa.Column("expediente_id", sa.BigInteger(), nullable=True),
        sa.Column("project_id", sa.BigInteger(), nullable=True),
        sa.Column("source_ref", sqlmodel.sql.sqltypes.AutoString(length=200), nullable=False),
        sa.Column("kind", sqlmodel.sql.sqltypes.AutoString(length=30), nullable=False),
        sa.Column("forum_organization_id", sa.BigInteger(), nullable=True),
        sa.Column("challenged_document_id", sa.BigInteger(), nullable=True),
        sa.Column("parent_proceeding_id", sa.BigInteger(), nullable=True),
        sa.Column("filed_on", sa.Date(), nullable=True),
        sa.Column("decided_on", sa.Date(), nullable=True),
        sa.Column("outcome_stated", sa.Text(), nullable=True),
        sa.Column("legal_source", sa.Text(), nullable=True),
        sa.Column("content_sha256", sqlmodel.sql.sqltypes.AutoString(length=64), nullable=True),
        sa.Column("import_run_id", sa.BigInteger(), nullable=True),
        sa.CheckConstraint(
            "kind IN ('reposicion', 'reclamacion', 'invalidacion', 'tribunal_ambiental', 'corte_apelaciones', 'casacion', 'sma_sanction', 'revision', 'caducidad', 'renuncia', 'pertinencia')",
            name=op.f("ck_proceeding_kind"),
        ),
        sa.CheckConstraint(
            "decided_on IS NULL OR filed_on IS NULL OR decided_on >= filed_on",
            name=op.f("ck_proceeding_decided_after_filed"),
        ),
        sa.CheckConstraint("num_nonnulls(expediente_id, project_id) = 1", name=op.f("ck_proceeding_one_owner")),
        sa.CheckConstraint("parent_proceeding_id <> id", name=op.f("ck_proceeding_not_own_parent")),
        sa.ForeignKeyConstraint(
            ["challenged_document_id"],
            ["document.id"],
            name=op.f("fk_proceeding_challenged_document_id_document"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["expediente_id"],
            ["expediente.id"],
            name=op.f("fk_proceeding_expediente_id_expediente"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["forum_organization_id"],
            ["organization.id"],
            name=op.f("fk_proceeding_forum_organization_id_organization"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["import_run_id"],
            ["import_run.id"],
            name=op.f("fk_proceeding_import_run_id_import_run"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["parent_proceeding_id"],
            ["proceeding.id"],
            name=op.f("fk_proceeding_parent_proceeding_id_proceeding"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["project_id"], ["project.id"], name=op.f("fk_proceeding_project_id_project"), ondelete="RESTRICT"
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_proceeding")),
        sa.UniqueConstraint(
            "expediente_id",
            "project_id",
            "kind",
            "source_ref",
            name=op.f("uq_proceeding_expediente_id_project_id_kind_source_ref"),
            postgresql_nulls_not_distinct=True,
        ),
    )
    op.create_index(
        op.f("ix_proceeding_challenged_document_id"), "proceeding", ["challenged_document_id"], unique=False
    )
    op.create_index(op.f("ix_proceeding_expediente_id"), "proceeding", ["expediente_id"], unique=False)
    op.create_index(op.f("ix_proceeding_forum_organization_id"), "proceeding", ["forum_organization_id"], unique=False)
    op.create_index(op.f("ix_proceeding_import_run_id"), "proceeding", ["import_run_id"], unique=False)
    op.create_index(op.f("ix_proceeding_parent_proceeding_id"), "proceeding", ["parent_proceeding_id"], unique=False)
    op.create_index(op.f("ix_proceeding_project_id"), "proceeding", ["project_id"], unique=False)
    op.create_table(
        "qualification",
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("id", sa.BigInteger(), nullable=False),
        sa.Column("expediente_id", sa.BigInteger(), nullable=False),
        sa.Column("kind", sqlmodel.sql.sqltypes.AutoString(length=30), nullable=False),
        sa.Column("document_id", sa.BigInteger(), nullable=False),
        sa.Column("number", sqlmodel.sql.sqltypes.AutoString(length=80), nullable=True),
        sa.Column("issued_on", sa.Date(), nullable=True),
        sa.Column("notified_on", sa.Date(), nullable=True),
        sa.Column("published_on", sa.Date(), nullable=True),
        sa.Column("outcome_stated", sqlmodel.sql.sqltypes.AutoString(length=30), nullable=True),
        sa.Column("content_sha256", sqlmodel.sql.sqltypes.AutoString(length=64), nullable=True),
        sa.Column("import_run_id", sa.BigInteger(), nullable=True),
        sa.CheckConstraint(
            "kind IN ('ice', 'rca', 'deemed_approval_certificate', 'committee_minutes')",
            name=op.f("ck_qualification_kind"),
        ),
        sa.CheckConstraint(
            "outcome_stated IN ('favourable', 'favourable_with_conditions', 'unfavourable', 'recommends_approval', 'recommends_rejection')",
            name=op.f("ck_qualification_outcome_stated"),
        ),
        sa.ForeignKeyConstraint(
            ["document_id"], ["document.id"], name=op.f("fk_qualification_document_id_document"), ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(
            ["expediente_id"],
            ["expediente.id"],
            name=op.f("fk_qualification_expediente_id_expediente"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["import_run_id"],
            ["import_run.id"],
            name=op.f("fk_qualification_import_run_id_import_run"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_qualification")),
        sa.UniqueConstraint("expediente_id", "document_id", name=op.f("uq_qualification_expediente_id_document_id")),
    )
    op.create_index(op.f("ix_qualification_document_id"), "qualification", ["document_id"], unique=False)
    op.create_index(op.f("ix_qualification_expediente_id"), "qualification", ["expediente_id"], unique=False)
    op.create_index(op.f("ix_qualification_import_run_id"), "qualification", ["import_run_id"], unique=False)
    op.create_table(
        "citizen_observation",
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("id", sa.BigInteger(), nullable=False),
        sa.Column("participation_process_id", sa.BigInteger(), nullable=False),
        sa.Column("party_id", sa.BigInteger(), nullable=False),
        sa.Column("document_id", sa.BigInteger(), nullable=False),
        sa.Column("submitted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("content_sha256", sqlmodel.sql.sqltypes.AutoString(length=64), nullable=True),
        sa.Column("import_run_id", sa.BigInteger(), nullable=True),
        sa.ForeignKeyConstraint(
            ["document_id"],
            ["document.id"],
            name=op.f("fk_citizen_observation_document_id_document"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["import_run_id"],
            ["import_run.id"],
            name=op.f("fk_citizen_observation_import_run_id_import_run"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["participation_process_id"],
            ["participation_process.id"],
            name=op.f("fk_citizen_observation_participation_process"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["party_id"], ["party.id"], name=op.f("fk_citizen_observation_party_id_party"), ondelete="RESTRICT"
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_citizen_observation")),
        sa.UniqueConstraint(
            "participation_process_id", "document_id", "party_id", name=op.f("uq_citizen_observation_natural_key")
        ),
    )
    op.create_index(op.f("ix_citizen_observation_document_id"), "citizen_observation", ["document_id"], unique=False)
    op.create_index(
        op.f("ix_citizen_observation_import_run_id"), "citizen_observation", ["import_run_id"], unique=False
    )
    op.create_index(
        op.f("ix_citizen_observation_participation_process_id"),
        "citizen_observation",
        ["participation_process_id"],
        unique=False,
    )
    op.create_index(op.f("ix_citizen_observation_party_id"), "citizen_observation", ["party_id"], unique=False)
    op.create_table(
        "proceeding_document",
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("proceeding_id", sa.BigInteger(), nullable=False),
        sa.Column("document_id", sa.BigInteger(), nullable=False),
        sa.Column("role", sqlmodel.sql.sqltypes.AutoString(length=40), nullable=False),
        sa.ForeignKeyConstraint(
            ["document_id"],
            ["document.id"],
            name=op.f("fk_proceeding_document_document_id_document"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["proceeding_id"],
            ["proceeding.id"],
            name=op.f("fk_proceeding_document_proceeding_id_proceeding"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("proceeding_id", "document_id", name=op.f("pk_proceeding_document")),
    )
    op.create_index(op.f("ix_proceeding_document_document_id"), "proceeding_document", ["document_id"], unique=False)
    op.create_table(
        "rca_commitment",
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("id", sa.BigInteger(), nullable=False),
        sa.Column("qualification_id", sa.BigInteger(), nullable=False),
        sa.Column("item_ref", sqlmodel.sql.sqltypes.AutoString(length=60), nullable=False),
        sa.Column("kind", sqlmodel.sql.sqltypes.AutoString(length=30), nullable=False),
        sa.Column("summary", sa.Text(), nullable=True),
        sa.Column("content_sha256", sqlmodel.sql.sqltypes.AutoString(length=64), nullable=True),
        sa.Column("import_run_id", sa.BigInteger(), nullable=True),
        sa.CheckConstraint(
            "kind IN ('condition', 'voluntary_commitment', 'monitoring')", name=op.f("ck_rca_commitment_kind")
        ),
        sa.ForeignKeyConstraint(
            ["import_run_id"],
            ["import_run.id"],
            name=op.f("fk_rca_commitment_import_run_id_import_run"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["qualification_id"],
            ["qualification.id"],
            name=op.f("fk_rca_commitment_qualification_id_qualification"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_rca_commitment")),
        sa.UniqueConstraint("qualification_id", "item_ref", name=op.f("uq_rca_commitment_qualification_id_item_ref")),
    )
    op.create_index(op.f("ix_rca_commitment_import_run_id"), "rca_commitment", ["import_run_id"], unique=False)
    op.create_index(op.f("ix_rca_commitment_qualification_id"), "rca_commitment", ["qualification_id"], unique=False)


def downgrade() -> None:
    op.drop_index(op.f("ix_rca_commitment_qualification_id"), table_name="rca_commitment")
    op.drop_index(op.f("ix_rca_commitment_import_run_id"), table_name="rca_commitment")
    op.drop_table("rca_commitment")
    op.drop_index(op.f("ix_proceeding_document_document_id"), table_name="proceeding_document")
    op.drop_table("proceeding_document")
    op.drop_index(op.f("ix_citizen_observation_party_id"), table_name="citizen_observation")
    op.drop_index(op.f("ix_citizen_observation_participation_process_id"), table_name="citizen_observation")
    op.drop_index(op.f("ix_citizen_observation_import_run_id"), table_name="citizen_observation")
    op.drop_index(op.f("ix_citizen_observation_document_id"), table_name="citizen_observation")
    op.drop_table("citizen_observation")
    op.drop_index(op.f("ix_qualification_import_run_id"), table_name="qualification")
    op.drop_index(op.f("ix_qualification_expediente_id"), table_name="qualification")
    op.drop_index(op.f("ix_qualification_document_id"), table_name="qualification")
    op.drop_table("qualification")
    op.drop_index(op.f("ix_proceeding_project_id"), table_name="proceeding")
    op.drop_index(op.f("ix_proceeding_parent_proceeding_id"), table_name="proceeding")
    op.drop_index(op.f("ix_proceeding_import_run_id"), table_name="proceeding")
    op.drop_index(op.f("ix_proceeding_forum_organization_id"), table_name="proceeding")
    op.drop_index(op.f("ix_proceeding_expediente_id"), table_name="proceeding")
    op.drop_index(op.f("ix_proceeding_challenged_document_id"), table_name="proceeding")
    op.drop_table("proceeding")
    op.drop_index(op.f("ix_participation_process_ordered_by_document_id"), table_name="participation_process")
    op.drop_index(op.f("ix_participation_process_import_run_id"), table_name="participation_process")
    op.drop_index(op.f("ix_participation_process_expediente_id"), table_name="participation_process")
    op.drop_table("participation_process")
