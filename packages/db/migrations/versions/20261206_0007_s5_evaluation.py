"""S5 (HIF-64): evaluation facts: ICSARAs, observations, pronouncements, Adendas and PAS (design §5.7, ADR-0020)

Revision ID: 0007
Revises: 0006
Create Date: 2026-12-06
"""

from collections.abc import Sequence

import sqlalchemy as sa
import sqlmodel  # SQLModel tables render their strings as sqlmodel.sql.sqltypes.AutoString
from alembic import op

revision: str = "0007"
down_revision: str | None = "0006"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "pas",
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("article", sa.SmallInteger(), autoincrement=False, nullable=False),
        sa.Column("title", sqlmodel.sql.sqltypes.AutoString(), nullable=False),
        sa.Column("kind", sqlmodel.sql.sqltypes.AutoString(length=20), nullable=False),
        sa.CheckConstraint("kind IN ('environmental', 'mixed', 'pronouncement')", name=op.f("ck_pas_kind")),
        sa.CheckConstraint("article > 0", name=op.f("ck_pas_article_positive")),
        sa.PrimaryKeyConstraint("article", name=op.f("pk_pas")),
    )
    op.create_table(
        "pas_grantor",
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("id", sa.BigInteger(), nullable=False),
        sa.Column("pas_article", sa.SmallInteger(), nullable=False),
        sa.Column("organization_id", sa.BigInteger(), nullable=False),
        sa.Column("valid_from", sa.Date(), nullable=True),
        sa.Column("valid_to", sa.Date(), nullable=True),
        sa.Column("inferred", sa.Boolean(), server_default="false", nullable=False),
        sa.CheckConstraint(
            "valid_to IS NULL OR valid_from IS NULL OR valid_to > valid_from", name=op.f("ck_pas_grantor_validity")
        ),
        sa.ForeignKeyConstraint(
            ["organization_id"],
            ["organization.id"],
            name=op.f("fk_pas_grantor_organization_id_organization"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["pas_article"], ["pas.article"], name=op.f("fk_pas_grantor_pas_article_pas"), ondelete="RESTRICT"
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_pas_grantor")),
        sa.UniqueConstraint(
            "pas_article",
            "organization_id",
            "valid_from",
            name=op.f("uq_pas_grantor_pas_article_organization_id_valid_from"),
            postgresql_nulls_not_distinct=True,
        ),
    )
    op.create_index(op.f("ix_pas_grantor_organization_id"), "pas_grantor", ["organization_id"], unique=False)
    op.create_index(op.f("ix_pas_grantor_pas_article"), "pas_grantor", ["pas_article"], unique=False)
    op.create_table(
        "expediente_permit",
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("id", sa.BigInteger(), nullable=False),
        sa.Column("expediente_id", sa.BigInteger(), nullable=False),
        sa.Column("pas_article", sa.SmallInteger(), nullable=False),
        sa.Column("document_id", sa.BigInteger(), nullable=True),
        sa.Column("content_sha256", sqlmodel.sql.sqltypes.AutoString(length=64), nullable=True),
        sa.Column("import_run_id", sa.BigInteger(), nullable=True),
        sa.ForeignKeyConstraint(
            ["document_id"],
            ["document.id"],
            name=op.f("fk_expediente_permit_document_id_document"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["expediente_id"],
            ["expediente.id"],
            name=op.f("fk_expediente_permit_expediente_id_expediente"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["import_run_id"],
            ["import_run.id"],
            name=op.f("fk_expediente_permit_import_run_id_import_run"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["pas_article"], ["pas.article"], name=op.f("fk_expediente_permit_pas_article_pas"), ondelete="RESTRICT"
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_expediente_permit")),
        sa.UniqueConstraint(
            "expediente_id", "pas_article", name=op.f("uq_expediente_permit_expediente_id_pas_article")
        ),
    )
    op.create_index(op.f("ix_expediente_permit_document_id"), "expediente_permit", ["document_id"], unique=False)
    op.create_index(op.f("ix_expediente_permit_expediente_id"), "expediente_permit", ["expediente_id"], unique=False)
    op.create_index(op.f("ix_expediente_permit_import_run_id"), "expediente_permit", ["import_run_id"], unique=False)
    op.create_index(op.f("ix_expediente_permit_pas_article"), "expediente_permit", ["pas_article"], unique=False)
    op.create_table(
        "icsara",
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("id", sa.BigInteger(), nullable=False),
        sa.Column("expediente_id", sa.BigInteger(), nullable=False),
        sa.Column("document_id", sa.BigInteger(), nullable=False),
        sa.Column("sequence", sa.SmallInteger(), nullable=False),
        sa.Column("kind", sqlmodel.sql.sqltypes.AutoString(length=20), nullable=False),
        sa.Column("answer_due_on", sa.Date(), nullable=True),
        sa.Column("content_sha256", sqlmodel.sql.sqltypes.AutoString(length=64), nullable=True),
        sa.Column("import_run_id", sa.BigInteger(), nullable=True),
        sa.CheckConstraint("kind IN ('icsara', 'complementario', 'additional')", name=op.f("ck_icsara_kind")),
        sa.CheckConstraint("sequence >= 1", name=op.f("ck_icsara_sequence_positive")),
        sa.ForeignKeyConstraint(
            ["document_id"], ["document.id"], name=op.f("fk_icsara_document_id_document"), ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(
            ["expediente_id"], ["expediente.id"], name=op.f("fk_icsara_expediente_id_expediente"), ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(
            ["import_run_id"], ["import_run.id"], name=op.f("fk_icsara_import_run_id_import_run"), ondelete="RESTRICT"
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_icsara")),
        sa.UniqueConstraint("document_id", name=op.f("uq_icsara_document_id")),
        sa.UniqueConstraint("expediente_id", "sequence", name=op.f("uq_icsara_expediente_id_sequence")),
    )
    op.create_index(op.f("ix_icsara_expediente_id"), "icsara", ["expediente_id"], unique=False)
    op.create_index(op.f("ix_icsara_import_run_id"), "icsara", ["import_run_id"], unique=False)
    op.create_table(
        "pronouncement",
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("id", sa.BigInteger(), nullable=False),
        sa.Column("expediente_id", sa.BigInteger(), nullable=False),
        sa.Column("document_id", sa.BigInteger(), nullable=False),
        sa.Column("organization_id", sa.BigInteger(), nullable=False),
        sa.Column("subject", sqlmodel.sql.sqltypes.AutoString(length=30), nullable=False),
        sa.Column("verdict", sqlmodel.sql.sqltypes.AutoString(length=30), nullable=False),
        sa.Column("letter_date", sa.Date(), nullable=True),
        sa.Column("content_sha256", sqlmodel.sql.sqltypes.AutoString(length=64), nullable=True),
        sa.Column("import_run_id", sa.BigInteger(), nullable=True),
        sa.CheckConstraint(
            "subject IN ('dia', 'eia', 'adenda', 'adenda_complementaria', 'ice')", name=op.f("ck_pronouncement_subject")
        ),
        sa.CheckConstraint(
            "verdict IN ('conforme', 'con_observaciones', 'no_participa', 'inconforme', 'other')",
            name=op.f("ck_pronouncement_verdict"),
        ),
        sa.ForeignKeyConstraint(
            ["document_id"], ["document.id"], name=op.f("fk_pronouncement_document_id_document"), ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(
            ["expediente_id"],
            ["expediente.id"],
            name=op.f("fk_pronouncement_expediente_id_expediente"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["import_run_id"],
            ["import_run.id"],
            name=op.f("fk_pronouncement_import_run_id_import_run"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["organization_id"],
            ["organization.id"],
            name=op.f("fk_pronouncement_organization_id_organization"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_pronouncement")),
        sa.UniqueConstraint("document_id", name=op.f("uq_pronouncement_document_id")),
    )
    op.create_index(op.f("ix_pronouncement_expediente_id"), "pronouncement", ["expediente_id"], unique=False)
    op.create_index(op.f("ix_pronouncement_import_run_id"), "pronouncement", ["import_run_id"], unique=False)
    op.create_index(op.f("ix_pronouncement_organization_id"), "pronouncement", ["organization_id"], unique=False)
    op.create_table(
        "adenda",
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("id", sa.BigInteger(), nullable=False),
        sa.Column("expediente_id", sa.BigInteger(), nullable=False),
        sa.Column("document_id", sa.BigInteger(), nullable=False),
        sa.Column("icsara_id", sa.BigInteger(), nullable=False),
        sa.Column("filed_on", sa.Date(), nullable=True),
        sa.Column("content_sha256", sqlmodel.sql.sqltypes.AutoString(length=64), nullable=True),
        sa.Column("import_run_id", sa.BigInteger(), nullable=True),
        sa.ForeignKeyConstraint(
            ["document_id"], ["document.id"], name=op.f("fk_adenda_document_id_document"), ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(
            ["expediente_id"], ["expediente.id"], name=op.f("fk_adenda_expediente_id_expediente"), ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(
            ["icsara_id"], ["icsara.id"], name=op.f("fk_adenda_icsara_id_icsara"), ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(
            ["import_run_id"], ["import_run.id"], name=op.f("fk_adenda_import_run_id_import_run"), ondelete="RESTRICT"
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_adenda")),
        sa.UniqueConstraint("document_id", name=op.f("uq_adenda_document_id")),
    )
    op.create_index(op.f("ix_adenda_expediente_id"), "adenda", ["expediente_id"], unique=False)
    op.create_index(op.f("ix_adenda_icsara_id"), "adenda", ["icsara_id"], unique=False)
    op.create_index(op.f("ix_adenda_import_run_id"), "adenda", ["import_run_id"], unique=False)
    op.create_table(
        "observation",
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("id", sa.BigInteger(), nullable=False),
        sa.Column("icsara_id", sa.BigInteger(), nullable=False),
        sa.Column("obs_key", sqlmodel.sql.sqltypes.AutoString(length=40), nullable=False),
        sa.Column("chapter_no", sqlmodel.sql.sqltypes.AutoString(length=10), nullable=False),
        sa.Column("chapter_title", sqlmodel.sql.sqltypes.AutoString(), nullable=True),
        sa.Column("number", sqlmodel.sql.sqltypes.AutoString(length=20), nullable=False),
        sa.Column("text", sqlmodel.sql.sqltypes.AutoString(), nullable=True),
        sa.Column("content_sha256", sqlmodel.sql.sqltypes.AutoString(length=64), nullable=True),
        sa.Column("import_run_id", sa.BigInteger(), nullable=True),
        sa.ForeignKeyConstraint(
            ["icsara_id"], ["icsara.id"], name=op.f("fk_observation_icsara_id_icsara"), ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(
            ["import_run_id"],
            ["import_run.id"],
            name=op.f("fk_observation_import_run_id_import_run"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_observation")),
        sa.UniqueConstraint("icsara_id", "obs_key", name=op.f("uq_observation_icsara_id_obs_key")),
    )
    op.create_index(op.f("ix_observation_icsara_id"), "observation", ["icsara_id"], unique=False)
    op.create_index(op.f("ix_observation_import_run_id"), "observation", ["import_run_id"], unique=False)
    op.create_table(
        "pronouncement_pas",
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("pronouncement_id", sa.BigInteger(), nullable=False),
        sa.Column("pas_article", sa.SmallInteger(), nullable=False),
        sa.ForeignKeyConstraint(
            ["pas_article"], ["pas.article"], name=op.f("fk_pronouncement_pas_pas_article_pas"), ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(
            ["pronouncement_id"],
            ["pronouncement.id"],
            name=op.f("fk_pronouncement_pas_pronouncement_id_pronouncement"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("pronouncement_id", "pas_article", name=op.f("pk_pronouncement_pas")),
    )
    op.create_index(op.f("ix_pronouncement_pas_pas_article"), "pronouncement_pas", ["pas_article"], unique=False)
    op.create_table(
        "observation_attribution",
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("id", sa.BigInteger(), nullable=False),
        sa.Column("observation_id", sa.BigInteger(), nullable=False),
        sa.Column("organization_id", sa.BigInteger(), nullable=False),
        sa.Column("document_id", sa.BigInteger(), nullable=True),
        sa.Column("content_sha256", sqlmodel.sql.sqltypes.AutoString(length=64), nullable=True),
        sa.Column("import_run_id", sa.BigInteger(), nullable=True),
        sa.ForeignKeyConstraint(
            ["document_id"],
            ["document.id"],
            name=op.f("fk_observation_attribution_document_id_document"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["import_run_id"],
            ["import_run.id"],
            name=op.f("fk_observation_attribution_import_run_id_import_run"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["observation_id"],
            ["observation.id"],
            name=op.f("fk_observation_attribution_observation_id_observation"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["organization_id"],
            ["organization.id"],
            name=op.f("fk_observation_attribution_organization_id_organization"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_observation_attribution")),
        sa.UniqueConstraint(
            "observation_id", "organization_id", name=op.f("uq_observation_attribution_observation_id_organization_id")
        ),
    )
    op.create_index(
        op.f("ix_observation_attribution_document_id"), "observation_attribution", ["document_id"], unique=False
    )
    op.create_index(
        op.f("ix_observation_attribution_import_run_id"), "observation_attribution", ["import_run_id"], unique=False
    )
    op.create_index(
        op.f("ix_observation_attribution_observation_id"), "observation_attribution", ["observation_id"], unique=False
    )
    op.create_index(
        op.f("ix_observation_attribution_organization_id"), "observation_attribution", ["organization_id"], unique=False
    )


def downgrade() -> None:
    op.drop_index(op.f("ix_observation_attribution_organization_id"), table_name="observation_attribution")
    op.drop_index(op.f("ix_observation_attribution_observation_id"), table_name="observation_attribution")
    op.drop_index(op.f("ix_observation_attribution_import_run_id"), table_name="observation_attribution")
    op.drop_index(op.f("ix_observation_attribution_document_id"), table_name="observation_attribution")
    op.drop_table("observation_attribution")
    op.drop_index(op.f("ix_pronouncement_pas_pas_article"), table_name="pronouncement_pas")
    op.drop_table("pronouncement_pas")
    op.drop_index(op.f("ix_observation_import_run_id"), table_name="observation")
    op.drop_index(op.f("ix_observation_icsara_id"), table_name="observation")
    op.drop_table("observation")
    op.drop_index(op.f("ix_adenda_import_run_id"), table_name="adenda")
    op.drop_index(op.f("ix_adenda_icsara_id"), table_name="adenda")
    op.drop_index(op.f("ix_adenda_expediente_id"), table_name="adenda")
    op.drop_table("adenda")
    op.drop_index(op.f("ix_pronouncement_organization_id"), table_name="pronouncement")
    op.drop_index(op.f("ix_pronouncement_import_run_id"), table_name="pronouncement")
    op.drop_index(op.f("ix_pronouncement_expediente_id"), table_name="pronouncement")
    op.drop_table("pronouncement")
    op.drop_index(op.f("ix_icsara_import_run_id"), table_name="icsara")
    op.drop_index(op.f("ix_icsara_expediente_id"), table_name="icsara")
    op.drop_table("icsara")
    op.drop_index(op.f("ix_expediente_permit_pas_article"), table_name="expediente_permit")
    op.drop_index(op.f("ix_expediente_permit_import_run_id"), table_name="expediente_permit")
    op.drop_index(op.f("ix_expediente_permit_expediente_id"), table_name="expediente_permit")
    op.drop_index(op.f("ix_expediente_permit_document_id"), table_name="expediente_permit")
    op.drop_table("expediente_permit")
    op.drop_index(op.f("ix_pas_grantor_pas_article"), table_name="pas_grantor")
    op.drop_index(op.f("ix_pas_grantor_organization_id"), table_name="pas_grantor")
    op.drop_table("pas_grantor")
    op.drop_table("pas")
