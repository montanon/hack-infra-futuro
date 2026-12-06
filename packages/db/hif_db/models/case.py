"""Cases and their history: runs of the Lean kernel (design §5.5, ADR-0018, ADR-0020).

A ``seia_case`` is one run of the kernel over an expediente: a replay of what happened, a live
evaluation, or a simulation. Its ``state`` changes only through ``CaseWriter.apply_transition``, which
appends one ``case_event`` per recorded row. Kernel values (state, event, actor) are stored as the
generated enums' text values with no CHECK, so a new Lean constructor needs no migration; the platform
refuses to start on any stored value its enums lack, whatever the row's kind.

An event row is one of three kinds:

* ``step``: the kernel's ``Transition`` row (``fsm.step``): source, event, actor, target, legal source,
  guards and whether the row is inferred;
* ``rejection``: a replay stopped here; the kernel's ``Rejection`` gives the reason and, when a rule
  says so, its legal source; the state does not move;
* ``assumption``: a replay that starts mid-process records the entry state it assumes, and why; it is
  not a kernel event, so it has no event or actor.

Every row bumps the case's ``version`` and takes the new version as its ``seq``. History is shown by ``seq``: pre-filing
steps have no ``occurred_at``.
"""

from datetime import datetime
from typing import Any

from sqlalchemy import Boolean, CheckConstraint, DateTime, Index, Integer, Text, UniqueConstraint, column, func
from sqlalchemy.dialects.postgresql import ARRAY
from sqlmodel import Field

from hif_db.models._base import Timestamped, fk_field, id_field, one_of
from hif_db.models.document import ONE_OWNER

CASE_MODES = ("replay", "live", "simulation")
EVENT_KINDS = ("step", "rejection", "assumption")
SHA256_HEX = "'^[0-9a-f]{64}$'"


def _text_array() -> Any:
    return Field(
        default_factory=list,
        sa_type=ARRAY(Text),
        sa_column_kwargs={"server_default": "{}", "nullable": False},
    )


class SeiaCase(Timestamped, table=True):
    """One run of the kernel. ``facts`` are the case's standing guard facts (design §5.5)."""

    __tablename__ = "seia_case"
    __table_args__ = (
        CheckConstraint(ONE_OWNER, name="one_owner"),
        CheckConstraint("expediente_id IS NOT NULL OR mode = 'simulation'", name="expediente_unless_simulation"),
        one_of("mode", CASE_MODES, "mode"),
        CheckConstraint("version >= 0", name="version_non_negative"),
        CheckConstraint(f"kernel_sha256 ~ {SHA256_HEX}", name="kernel_sha256_hex"),
        Index(
            "uq_seia_case_current_expediente",
            "expediente_id",
            unique=True,
            postgresql_where=column("current").is_(True),
        ),
        Index(None, "state"),
    )

    id: int = id_field()  # set by the database at flush; never read before
    expediente_id: int | None = fk_field("expediente.id", nullable=True)
    project_id: int | None = fk_field("project.id", nullable=True)
    mode: str = Field(max_length=12)
    current: bool = Field(default=False, sa_type=Boolean, sa_column_kwargs={"server_default": "false"})
    state: str = Field(sa_type=Text)  # a kernel State value
    facts: list[str] = _text_array()
    version: int = Field(default=0, sa_type=Integer, sa_column_kwargs={"server_default": "0"})
    kernel_sha256: str = Field(max_length=64)  # fsm.KERNEL_SHA256 of the last recorded row
    opened_at: datetime = Field(  # server default
        default=None,
        sa_type=DateTime(timezone=True),
        sa_column_kwargs={"server_default": func.now(), "nullable": False},
    )
    state_since: datetime = Field(  # server default; the writer moves it with each step
        default=None,
        sa_type=DateTime(timezone=True),
        sa_column_kwargs={"server_default": func.now(), "nullable": False},
    )


class CaseEvent(Timestamped, table=True):
    """One recorded row of a case's history, in ``seq`` order."""

    __tablename__ = "case_event"
    __table_args__ = (
        UniqueConstraint("case_id", "seq"),
        UniqueConstraint("case_id", "idempotency_key"),
        one_of("kind", EVENT_KINDS, "kind"),
        CheckConstraint("seq >= 1", name="seq_positive"),
        CheckConstraint("(to_state IS NULL) = (kind = 'rejection')", name="to_state_unless_rejection"),
        CheckConstraint("(event IS NULL) = (kind = 'assumption')", name="event_unless_assumption"),
        CheckConstraint("(actor IS NULL) = (kind = 'assumption')", name="actor_unless_assumption"),
        CheckConstraint("(rejection_reason IS NOT NULL) = (kind = 'rejection')", name="reason_iff_rejection"),
        CheckConstraint("legal_source IS NOT NULL OR kind = 'rejection'", name="legal_source_unless_rejection"),
        CheckConstraint("NOT inferred OR kind = 'step'", name="inferred_only_steps"),
        CheckConstraint(f"kernel_sha256 ~ {SHA256_HEX}", name="kernel_sha256_hex"),
    )

    id: int = id_field()  # set by the database at flush; never read before
    case_id: int = fk_field("seia_case.id")
    seq: int
    kind: str = Field(max_length=12)
    event: str | None = Field(default=None, sa_type=Text)  # a kernel Event value; none for an assumption
    actor: str | None = Field(default=None, sa_type=Text)  # a kernel Actor value; none for an assumption
    from_state: str = Field(sa_type=Text)
    to_state: str | None = Field(default=None, sa_type=Text)  # none for a rejection: the state does not move
    guards: list[str] = _text_array()
    inferred: bool = Field(default=False, sa_type=Boolean, sa_column_kwargs={"server_default": "false"})
    legal_source: str | None = None  # the rule; for an assumption, why the entry state is assumed
    rejection_reason: str | None = None
    # Who took the step: the keyed hash of the login's Cognito subject, never the subject (ADR-0037,
    # HIF-214); none for a seed, a replay or the clock.
    taken_by: str | None = Field(default=None, sa_type=Text)
    kernel_sha256: str = Field(max_length=64)
    party_id: int | None = fk_field("party.id", nullable=True)
    document_id: int | None = fk_field("document.id", nullable=True)  # the fact that evidences it
    occurred_at: datetime | None = Field(default=None, sa_type=DateTime(timezone=True))  # legal time; none pre-filing
    recorded_at: datetime = Field(  # server default
        default=None,
        sa_type=DateTime(timezone=True),
        sa_column_kwargs={"server_default": func.now(), "nullable": False},
    )
    idempotency_key: str = Field(max_length=200)
