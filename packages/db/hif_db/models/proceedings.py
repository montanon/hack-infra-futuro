"""Participation, decisions and proceedings: what the documents say, never where a case is (design §5.8).

Every row here is a fact an importer copies from e-SEIA, a court or the SMA. ``outcome_stated`` is what
a document says (an RCA favourable or not, a ruling's operative part); where a case *is* lives only in
``seia_case.state`` (design §3, decision 3). A ``proceeding`` is the e-SEIA or court record of a remedy or
a project-level procedure; its kernel counterpart is the case's events.

* A ``participation_process`` is one PAC, PCPI or indigenous-meetings round of an expediente.
* A ``citizen_observation`` links one observer (a ``party``, by role and ``appearance_ref``) to the
  document that carries the observation. Natural persons are never named here or in ``party``.
* A ``qualification`` is the ICE, the RCA, a deemed-approval certificate or committee minutes, with
  what it states; ``rca_commitment`` lists an RCA's conditions and commitments by section.
* A ``proceeding`` belongs to exactly one owner, an expediente or (for a pertinencia or an SMA elusion
  case) a project, like documents. It targets the act it challenges, and accumulated court cases share
  a parent. ``proceeding_document`` lists the documents of a proceeding and the role each plays.
"""

from datetime import date, datetime

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKeyConstraint,
    SmallInteger,
    Text,
    UniqueConstraint,
)
from sqlalchemy.sql.elements import conv
from sqlmodel import Field

from hif_db.models._base import Timestamped, content_hash_field, fk_field, id_field, import_run_field, one_of
from hif_db.models.document import ONE_OWNER

PARTICIPATION_KINDS = ("pac", "pac_new_round", "pcpi", "pcpi_new_round", "indigenous_meetings")
QUALIFICATION_KINDS = ("ice", "rca", "deemed_approval_certificate", "committee_minutes")
QUALIFICATION_OUTCOMES = (
    "favourable",
    "favourable_with_conditions",
    "unfavourable",
    "recommends_approval",
    "recommends_rejection",
)
COMMITMENT_KINDS = ("condition", "voluntary_commitment", "monitoring")
PROCEEDING_KINDS = (
    "reposicion",
    "reclamacion",
    "invalidacion",
    "tribunal_ambiental",
    "corte_apelaciones",
    "casacion",
    "sma_sanction",
    "revision",
    "caducidad",
    "renuncia",
    "pertinencia",
)


class ParticipationProcess(Timestamped, table=True):
    """One participation round of an expediente. ``round`` is null when the kind has a single round."""

    __tablename__ = "participation_process"
    __table_args__ = (
        UniqueConstraint("expediente_id", "kind", "round", postgresql_nulls_not_distinct=True),
        one_of("kind", PARTICIPATION_KINDS, "kind"),
        CheckConstraint("round IS NULL OR round >= 1", name="round_positive"),
        CheckConstraint("closes_on IS NULL OR opens_on IS NULL OR closes_on >= opens_on", name="closes_after_opens"),
    )

    id: int = id_field()  # set by the database at flush; never read before
    expediente_id: int = fk_field("expediente.id")
    kind: str = Field(max_length=30)
    round: int | None = Field(default=None, sa_type=SmallInteger)
    opens_on: date | None = Field(default=None, sa_type=Date)
    closes_on: date | None = Field(default=None, sa_type=Date)
    ordered_by_document_id: int | None = fk_field("document.id", nullable=True)  # the resolution that opens it
    content_sha256: str | None = content_hash_field()
    import_run_id: int | None = import_run_field()


class CitizenObservation(Timestamped, table=True):
    """One observer's observation in a participation process: a compiled PAC document holds several."""

    __tablename__ = "citizen_observation"
    __table_args__ = (
        UniqueConstraint(
            "participation_process_id",
            "document_id",
            "party_id",
            name=conv("uq_citizen_observation_natural_key"),  # the generated name passes Postgres's 63 characters
        ),
        ForeignKeyConstraint(
            ["participation_process_id"],
            ["participation_process.id"],
            name=conv("fk_citizen_observation_participation_process"),  # the generated name passes 63 too
            ondelete="RESTRICT",
        ),
    )

    id: int = id_field()  # set by the database at flush; never read before
    participation_process_id: int = Field(sa_type=BigInteger, index=True)  # FK declared above, named
    party_id: int = fk_field("party.id")  # natural persons by role and appearance, never by name
    document_id: int = fk_field("document.id")
    submitted_at: datetime | None = Field(default=None, sa_type=DateTime(timezone=True))
    # A keyed HMAC of the filer's Cognito subject, never the subject (ADR-0037, HIF-214): it tells whether a
    # caller filed here. None for an imported observation, or when the server has no key.
    filer_key: str | None = Field(default=None, max_length=64, index=True)
    content_sha256: str | None = content_hash_field()
    import_run_id: int | None = import_run_field()


class Qualification(Timestamped, table=True):
    """A decision document of the evaluation and what it states: the ICE, the RCA, a deemed approval."""

    __tablename__ = "qualification"
    __table_args__ = (
        UniqueConstraint("expediente_id", "document_id"),
        one_of("kind", QUALIFICATION_KINDS, "kind"),
        one_of("outcome_stated", QUALIFICATION_OUTCOMES, "outcome_stated"),
    )

    id: int = id_field()  # set by the database at flush; never read before
    expediente_id: int = fk_field("expediente.id")
    kind: str = Field(max_length=30)
    document_id: int = fk_field("document.id")
    number: str | None = Field(default=None, max_length=80)  # the resolution number as printed
    issued_on: date | None = Field(default=None, sa_type=Date)
    notified_on: date | None = Field(default=None, sa_type=Date)
    published_on: date | None = Field(default=None, sa_type=Date)
    outcome_stated: str | None = Field(default=None, max_length=30)  # what the document says, not a case state
    content_sha256: str | None = content_hash_field()
    import_run_id: int | None = import_run_field()


class RcaCommitment(Timestamped, table=True):
    """A condition, voluntary commitment or monitoring duty of an RCA, by the section that states it."""

    __tablename__ = "rca_commitment"
    __table_args__ = (
        UniqueConstraint("qualification_id", "item_ref"),
        one_of("kind", COMMITMENT_KINDS, "kind"),
    )

    id: int = id_field()  # set by the database at flush; never read before
    qualification_id: int = fk_field("qualification.id")
    item_ref: str = Field(max_length=60)  # the RCA's section: "9.4.1"
    kind: str = Field(max_length=30)
    summary: str | None = Field(default=None, sa_type=Text)
    content_sha256: str | None = content_hash_field()
    import_run_id: int | None = import_run_field()


class Proceeding(Timestamped, table=True):
    """The record of a remedy, court case, SMA case or project-level procedure (a pertinencia)."""

    __tablename__ = "proceeding"
    __table_args__ = (
        UniqueConstraint("expediente_id", "project_id", "kind", "source_ref", postgresql_nulls_not_distinct=True),
        CheckConstraint(ONE_OWNER, name="one_owner"),
        one_of("kind", PROCEEDING_KINDS, "kind"),
        CheckConstraint("parent_proceeding_id <> id", name="not_own_parent"),
        CheckConstraint("decided_on IS NULL OR filed_on IS NULL OR decided_on >= filed_on", name="decided_after_filed"),
    )

    id: int = id_field()  # set by the database at flush; never read before
    expediente_id: int | None = fk_field("expediente.id", nullable=True)
    project_id: int | None = fk_field("project.id", nullable=True)
    source_ref: str = Field(max_length=200)  # the recurso's e-SEIA id, the court rol R-271-2020, the SMA case id
    kind: str = Field(max_length=30)
    forum_organization_id: int | None = fk_field("organization.id", nullable=True)  # who decides it
    challenged_document_id: int | None = fk_field("document.id", nullable=True)  # the act it targets
    parent_proceeding_id: int | None = fk_field("proceeding.id", nullable=True)  # accumulated court cases
    filed_on: date | None = Field(default=None, sa_type=Date)
    decided_on: date | None = Field(default=None, sa_type=Date)
    outcome_stated: str | None = Field(default=None, sa_type=Text)  # what the ruling says; open wording
    legal_source: str | None = Field(default=None, sa_type=Text)  # the article it is brought under
    content_sha256: str | None = content_hash_field()
    import_run_id: int | None = import_run_field()


class ProceedingDocument(Timestamped, table=True):
    """A document of a proceeding and the role it plays there (``filing``, ``admissibility``, ``ruling``)."""

    __tablename__ = "proceeding_document"

    proceeding_id: int = Field(foreign_key="proceeding.id", ondelete="RESTRICT", primary_key=True, sa_type=BigInteger)
    document_id: int = Field(
        foreign_key="document.id", ondelete="RESTRICT", primary_key=True, sa_type=BigInteger, index=True
    )
    role: str = Field(max_length=40)  # an open set: filing, admissibility, ruling, ...


__all__ = [
    "CitizenObservation",
    "ParticipationProcess",
    "Proceeding",
    "ProceedingDocument",
    "Qualification",
    "RcaCommitment",
]
