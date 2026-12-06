"""Evaluation facts: ICSARAs and their observations, pronouncements, Adendas and PAS (design §5.7).

Only what the documents state. Who an observation is attributed to is stored only when the ICSARA text
says so; every reading that needed an annotator's judgement is a gold label (design §5.9). Each fact table
has a full natural key, so its importer upserts and never checks then inserts. An observation's official
text is loaded only from the private submodule, never in fixtures. A PAS is keyed by its RSEIA article.
"""

from datetime import date
from typing import Any

from sqlalchemy import BigInteger, Boolean, CheckConstraint, SmallInteger, UniqueConstraint
from sqlmodel import Field

from hif_db.models._base import Timestamped, content_hash_field, fk_field, id_field, import_run_field, one_of

ICSARA_KINDS = ("icsara", "complementario", "additional")
PRONOUNCEMENT_SUBJECTS = ("dia", "eia", "adenda", "adenda_complementaria", "ice")
PRONOUNCEMENT_VERDICTS = ("conforme", "con_observaciones", "no_participa", "inconforme", "other")
PAS_KINDS = ("environmental", "mixed", "pronouncement")


def _unique_document() -> Any:
    """A foreign key to the document a fact is read from; its UNIQUE constraint is its index."""
    return Field(default=None, foreign_key="document.id", ondelete="RESTRICT", sa_type=BigInteger, nullable=False)


def _pas_fk(*, primary_key: bool = False) -> Any:
    """A foreign key to a PAS article (``SMALLINT``, the official code)."""
    if primary_key:
        return Field(foreign_key="pas.article", ondelete="RESTRICT", primary_key=True, sa_type=SmallInteger, index=True)
    return fk_field("pas.article", sa_type=SmallInteger)


class Icsara(Timestamped, table=True):
    """One ICSARA (or complementary ICSARA) of an expediente, numbered in the order issued."""

    __tablename__ = "icsara"
    __table_args__ = (
        UniqueConstraint("expediente_id", "sequence"),
        UniqueConstraint("document_id"),
        one_of("kind", ICSARA_KINDS, "kind"),
        CheckConstraint("sequence >= 1", name="sequence_positive"),
    )

    id: int = id_field()  # set by the database at flush; never read before
    expediente_id: int = fk_field("expediente.id")
    document_id: int = _unique_document()
    sequence: int = Field(sa_type=SmallInteger)  # 1, 2, 3...; a court-ordered retroaction adds a new one
    kind: str = Field(max_length=20)
    answer_due_on: date | None = None
    content_sha256: str | None = content_hash_field()
    import_run_id: int | None = import_run_field()


class Observation(Timestamped, table=True):
    """One observation of an ICSARA, keyed as the gold sets key it (``R1-C1-001``, ``R2-C1-1.1``)."""

    __tablename__ = "observation"
    __table_args__ = (UniqueConstraint("icsara_id", "obs_key"),)

    id: int = id_field()  # set by the database at flush; never read before
    icsara_id: int = fk_field("icsara.id")
    obs_key: str = Field(max_length=40)
    chapter_no: str = Field(max_length=10)  # as printed: "1", "10", or a Roman "XVII"
    chapter_title: str | None = None
    number: str = Field(max_length=20)  # "1", "10.7"
    text: str | None = None  # SEA's official text; private submodule only
    content_sha256: str | None = content_hash_field()
    import_run_id: int | None = import_run_field()


class Pronouncement(Timestamped, table=True):
    """An agency's letter on a DIA, EIA, Adenda or ICE; the verdict is read from the document type."""

    __tablename__ = "pronouncement"
    __table_args__ = (
        UniqueConstraint("document_id"),
        one_of("subject", PRONOUNCEMENT_SUBJECTS, "subject"),
        one_of("verdict", PRONOUNCEMENT_VERDICTS, "verdict"),
    )

    id: int = id_field()  # set by the database at flush; never read before
    expediente_id: int = fk_field("expediente.id")
    document_id: int = _unique_document()
    organization_id: int = fk_field("organization.id")
    subject: str = Field(max_length=30)
    verdict: str = Field(max_length=30)
    letter_date: date | None = None
    content_sha256: str | None = content_hash_field()
    import_run_id: int | None = import_run_field()


class ObservationAttribution(Timestamped, table=True):
    """An organisation the ICSARA text itself names as the source of an observation."""

    __tablename__ = "observation_attribution"
    __table_args__ = (UniqueConstraint("observation_id", "organization_id"),)

    id: int = id_field()  # set by the database at flush; never read before
    observation_id: int = fk_field("observation.id")
    organization_id: int = fk_field("organization.id")
    document_id: int | None = fk_field("document.id", nullable=True)  # where the text says so
    content_sha256: str | None = content_hash_field()
    import_run_id: int | None = import_run_field()


class Adenda(Timestamped, table=True):
    """An Adenda (or complementary Adenda): the titular's answer to one ICSARA."""

    __tablename__ = "adenda"
    __table_args__ = (UniqueConstraint("document_id"),)

    id: int = id_field()  # set by the database at flush; never read before
    expediente_id: int = fk_field("expediente.id")
    document_id: int = _unique_document()
    icsara_id: int = fk_field("icsara.id")  # the ICSARA it answers
    filed_on: date | None = None
    content_sha256: str | None = content_hash_field()
    import_run_id: int | None = import_run_field()


class Pas(Timestamped, table=True):
    """A sectoral environmental permit (PAS), keyed by its RSEIA article (``140``)."""

    __tablename__ = "pas"
    __table_args__ = (
        one_of("kind", PAS_KINDS, "kind"),
        CheckConstraint("article > 0", name="article_positive"),
    )

    article: int = Field(primary_key=True, sa_type=SmallInteger, sa_column_kwargs={"autoincrement": False})
    title: str
    kind: str = Field(max_length=20)


class PasGrantor(Timestamped, table=True):
    """An organisation that grants a PAS over a period; joint grantors are one row each."""

    __tablename__ = "pas_grantor"
    __table_args__ = (
        UniqueConstraint("pas_article", "organization_id", "valid_from", postgresql_nulls_not_distinct=True),
        CheckConstraint("valid_to IS NULL OR valid_from IS NULL OR valid_to > valid_from", name="validity"),
    )

    id: int = id_field()  # set by the database at flush; never read before
    pas_article: int = _pas_fk()
    organization_id: int = fk_field("organization.id")
    valid_from: date | None = None  # none: since the PAS exists
    valid_to: date | None = None  # none: still in force
    inferred: bool = Field(default=False, sa_type=Boolean, sa_column_kwargs={"server_default": "false"})


class ExpedientePermit(Timestamped, table=True):
    """A PAS an expediente declares or is pronounced on."""

    __tablename__ = "expediente_permit"
    __table_args__ = (UniqueConstraint("expediente_id", "pas_article"),)

    id: int = id_field()  # set by the database at flush; never read before
    expediente_id: int = fk_field("expediente.id")
    pas_article: int = _pas_fk()
    document_id: int | None = fk_field("document.id", nullable=True)  # where it is declared or pronounced
    content_sha256: str | None = content_hash_field()
    import_run_id: int | None = import_run_field()


class PronouncementPas(Timestamped, table=True):
    """A PAS a pronouncement speaks to."""

    __tablename__ = "pronouncement_pas"

    pronouncement_id: int = Field(
        foreign_key="pronouncement.id", ondelete="RESTRICT", primary_key=True, sa_type=BigInteger
    )
    pas_article: int = _pas_fk(primary_key=True)
