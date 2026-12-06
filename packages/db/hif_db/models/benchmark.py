"""Benchmark and gold (design §5.9): annotators' judgements, checkers' output and their scores, apart from facts.

A gold label never overwrites a fact, and a finding never overwrites a gold label. Gold rows hold keys,
chapters, labels and locators only: SEA's observation text stays in the private submodule. Nothing here is
updated in place once written: a re-annotation is a new ``gold_set`` version and a re-score a new
``run_score``. ``checker_run`` is a run's result; the work of producing it (leases, retries, checkpoints)
is ``checker_run_attempt``, and each model response an attempt requests is a ``model_response`` stored under
its ``response_id`` (HIF-233). Composite foreign keys make the joins provable: a match ties a finding of the
scored run to an item of the scored gold set, and a run's input ties a file to the blob its parse read.
"""

from datetime import datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKeyConstraint,
    Index,
    Integer,
    Numeric,
    SmallInteger,
    Text,
    UniqueConstraint,
    column,
    func,
)
from sqlalchemy.dialects.postgresql import ARRAY, JSONB
from sqlmodel import Field

from hif_db.models._base import Timestamped, fk_field, hex_sha256, id_field, jsonb_field, one_of

BENCHMARK_ROLES = ("positive", "negative", "process_path")
GOLD_TASKS = ("detectability", "attribution", "attribution_items", "adenda_answer", "round2_thread")
DETECTABLE = "pre_filing_detectable"
FINDING_KINDS = ("missing_mandatory", "cross_chapter_mismatch", "internal_contradiction", "unanswered_request", "other")
"""The gold's ``detect_kind`` vocabulary: what a finding claims is wrong (``scripts/benchmark/findings.py``)."""
CONFIDENCES = ("high", "medium", "low")
PASSES = ("agreed", "adjudicated")
LINK_RELATIONS = ("attributed_to", "parent_observation", "answered_by", "matches_observation")
LINK_TARGETS = ("organization", "observation", "document", "gold_item")
LINK_STRENGTHS = ("exact", "partial")
RUN_STATUSES = ("queued", "running", "succeeded", "failed", "cancelled")
ATTEMPT_ERRORS = (
    "budget_exceeded",
    "run_timeout",
    "invalid_output",
    "model_unavailable",
    "lease_expired",
    "input_unavailable",
    "internal_error",
    "released",
    "cancelled",
)
"""Why an attempt ended without success: the evaluator's error codes, then two end reasons that are not errors
(``released``: a deploy handed the run back without spending an attempt; ``cancelled``: its run was cancelled)."""
RESPONSE_STATUSES = ("queued", "in_progress", "completed", "failed", "cancelled", "incomplete")
"""A Responses API response's ``status``, as OpenAI reports it."""
DEFAULT_TOKEN_BUDGET = 3_000_000  # per run, summed over every response of every attempt (HIF-219)
MAX_REFS = 5  # scripts/benchmark/findings.py


def _bigint(*, index: bool = True) -> Any:
    """A ``BIGINT`` column whose foreign key is composite, declared in ``__table_args__``."""
    return Field(sa_type=BigInteger, index=index)


def _leading_fk(target: str, *, nullable: bool = False) -> Any:
    """A foreign key that leads a unique key or composite index, which serves as its index."""
    if nullable:
        return Field(default=None, foreign_key=target, ondelete="RESTRICT", sa_type=BigInteger, nullable=True)
    return Field(foreign_key=target, ondelete="RESTRICT", sa_type=BigInteger)


def _counter(sa_type: Any = Integer) -> Any:
    return Field(default=0, sa_type=sa_type, sa_column_kwargs={"server_default": "0", "nullable": False})


def _text_array() -> Any:
    return Field(
        default_factory=list, sa_type=ARRAY(Text), sa_column_kwargs={"server_default": "{}", "nullable": False}
    )


def _timestamptz(*, nullable: bool) -> Any:
    if nullable:
        return Field(default=None, sa_type=DateTime(timezone=True), nullable=True)
    return Field(sa_type=DateTime(timezone=True), sa_column_kwargs={"server_default": func.now(), "nullable": False})


def _non_negative(*columns: str) -> tuple[CheckConstraint, ...]:
    return tuple(CheckConstraint(f"{c} >= 0", name=f"{c}_non_negative") for c in columns)


def _refs_well_formed(column_name: str, low: int, high: int) -> tuple[CheckConstraint, ...]:
    return (
        CheckConstraint(f"cardinality({column_name}) BETWEEN {low} AND {high}", name=f"{column_name}_count"),
        CheckConstraint(
            f"array_position({column_name}, NULL) IS NULL AND NOT ('' = ANY({column_name}))",
            name=f"{column_name}_non_empty",
        ),
    )


class BenchmarkCase(Timestamped, table=True):
    """An expediente the checkers are measured on (``st5``, ``kimal-lo-aguirre``), and what it is evidence of."""

    __tablename__ = "benchmark_case"
    __table_args__ = (UniqueConstraint("slug"), one_of("role", BENCHMARK_ROLES, "role"))

    id: int = id_field()  # set by the database at flush; never read before
    slug: str = Field(max_length=60)
    expediente_id: int = fk_field("expediente.id")
    title: str
    role: str = Field(max_length=20)


class GoldSet(Timestamped, table=True):
    """One version of one annotated file; a changed file is a new version, the old one is kept."""

    __tablename__ = "gold_set"
    __table_args__ = (
        UniqueConstraint("slug", "version"),
        one_of("task", GOLD_TASKS, "task"),
        hex_sha256("source_sha256"),
        CheckConstraint("version >= 1", name="version_positive"),
    )

    id: int = id_field()  # set by the database at flush; never read before
    slug: str = Field(max_length=60)  # st5-icsara1
    version: int = Field(sa_type=SmallInteger)
    benchmark_case_id: int = fk_field("benchmark_case.id")
    task: str = Field(max_length=30)
    source_path: str  # repository-relative path of the CSV
    source_sha256: str = Field(max_length=64)
    data_source_id: int = fk_field("data_source.id")


class GoldItem(Timestamped, table=True):
    """One annotated row: an observation's label, kind, chapter and evidence locators. Never its text."""

    __tablename__ = "gold_item"
    __table_args__ = (
        UniqueConstraint("gold_set_id", "item_key"),
        UniqueConstraint("id", "gold_set_id"),  # target of finding_match's composite key
        one_of("kind", FINDING_KINDS, "kind"),
        one_of("confidence", CONFIDENCES, "confidence"),
        one_of("passes", PASSES, "passes"),
        CheckConstraint(f"(label = '{DETECTABLE}') = (kind IS NOT NULL)", name="kind_iff_detectable"),
        CheckConstraint("chapter_no <> ''", name="chapter_no_non_empty"),
    )

    id: int = id_field()  # set by the database at flush; never read before
    gold_set_id: int = _leading_fk("gold_set.id")
    item_key: str = Field(max_length=40)  # the CSV's row key: R1-C1-001, K1-I-0005
    observation_id: int | None = fk_field("observation.id", nullable=True)  # null until its ICSARA is imported
    chapter_no: str = Field(max_length=10)  # as observation.chapter_no prints it: "1", "XVII"
    label: str = Field(max_length=40)
    kind: str | None = Field(default=None, max_length=30)  # what a checker should flag; detectable rows only
    evidence_refs: list[str] = _text_array()  # locators, as findings cite them
    confidence: str = Field(max_length=10)
    passes: str = Field(max_length=12)
    attributes: dict[str, Any] = jsonb_field()  # per-task vocabulary columns (first/blind pass); never notes


class GoldLink(Timestamped, table=True):
    """A many-to-many judgement: a round-2 item's parent, an attribution, a letter item's observation."""

    __tablename__ = "gold_link"
    __table_args__ = (
        UniqueConstraint("gold_item_id", "relation", "target_type", "target_key"),
        one_of("relation", LINK_RELATIONS, "relation"),
        one_of("target_type", LINK_TARGETS, "target_type"),
        one_of("strength", LINK_STRENGTHS, "strength"),
    )

    id: int = id_field()  # set by the database at flush; never read before
    gold_item_id: int = _leading_fk("gold_item.id")
    relation: str = Field(max_length=30)
    target_type: str = Field(max_length=20)
    target_key: str = Field(max_length=60)  # a text key, so it can name a row the database does not hold
    strength: str = Field(max_length=10)


class Checker(Timestamped, table=True):
    """A program that reads a filing and emits findings, one row per version."""

    __tablename__ = "checker"
    __table_args__ = (UniqueConstraint("slug", "version"),)

    id: int = id_field()  # set by the database at flush; never read before
    slug: str = Field(max_length=60)
    version: str = Field(max_length=40)
    description: str


class CheckerRun(Timestamped, table=True):
    """One run of a checker on an expediente, or on a project not yet filed: its result, status and final totals.
    It belongs to exactly one of the two; a filed project's run names the expediente, which names the project.
    Its attempts do the work, within ``token_budget`` tokens in all."""

    __tablename__ = "checker_run"
    __table_args__ = (
        one_of("status", RUN_STATUSES, "status"),
        hex_sha256("findings_sha256"),
        CheckConstraint("(status = 'succeeded') = (findings_sha256 IS NOT NULL)", name="findings_iff_succeeded"),
        CheckConstraint("num_nonnulls(project_id, expediente_id) = 1", name="one_owner"),
        CheckConstraint("token_budget > 0", name="token_budget_positive"),
        *_non_negative("cost_usd", "tokens_in", "tokens_out"),
        Index(None, "expediente_id", "created_at"),
        Index(None, "project_id", "created_at"),
    )

    id: int = id_field()  # set by the database at flush; never read before
    checker_id: int = fk_field("checker.id")
    expediente_id: int | None = _leading_fk("expediente.id", nullable=True)
    project_id: int | None = _leading_fk("project.id", nullable=True)  # a project evaluated before filing
    case_id: int | None = fk_field("seia_case.id", nullable=True)  # the kernel case it ran inside, if any
    model: str = Field(max_length=100)
    params: dict[str, Any] = jsonb_field()
    status: str = Field(default="queued", max_length=10, sa_column_kwargs={"server_default": "queued"})
    findings_sha256: str | None = Field(default=None, max_length=64)  # set exactly when it succeeded
    cost_usd: Decimal = Field(
        default=Decimal(0), sa_type=Numeric(12, 4), sa_column_kwargs={"server_default": "0", "nullable": False}
    )
    tokens_in: int = _counter(BigInteger)
    tokens_out: int = _counter(BigInteger)
    token_budget: int = Field(
        default=DEFAULT_TOKEN_BUDGET,
        sa_type=BigInteger,
        sa_column_kwargs={"server_default": str(DEFAULT_TOKEN_BUDGET), "nullable": False},
    )
    summary: str | None = Field(default=None, sa_type=Text, nullable=True)  # the evaluation's 2-3 sentence synthesis


class CheckerRunAttempt(Timestamped, table=True):
    """One try at a run under a lease. Only one unfinished attempt per run may exist: it holds the lease."""

    __tablename__ = "checker_run_attempt"
    __table_args__ = (
        UniqueConstraint("checker_run_id", "attempt_no"),
        CheckConstraint("attempt_no >= 1", name="attempt_no_positive"),
        CheckConstraint("lease_until > started_at", name="lease_after_start"),
        CheckConstraint("finished_at IS NULL OR finished_at >= started_at", name="finished_after_start"),
        CheckConstraint("error IS NULL OR finished_at IS NOT NULL", name="error_only_when_finished"),
        one_of("error", ATTEMPT_ERRORS, "error"),
        CheckConstraint("lease_owner <> ''", name="lease_owner_non_empty"),
        *_non_negative("tokens_in", "tokens_out"),
        Index(
            "uq_checker_run_attempt_unfinished",
            "checker_run_id",
            unique=True,
            postgresql_where=column("finished_at").is_(None),
        ),
    )

    id: int = id_field()  # set by the database at flush; never read before
    checker_run_id: int = _leading_fk("checker_run.id")
    attempt_no: int = Field(sa_type=SmallInteger)
    lease_until: datetime = Field(sa_type=DateTime(timezone=True))
    lease_owner: str = Field(max_length=100)  # the worker holding the lease (hostname-pid)
    tokens_in: int = _counter(BigInteger)
    tokens_out: int = _counter(BigInteger)
    checkpoint: dict[str, Any] = jsonb_field()  # where a retry resumes
    started_at: datetime = _timestamptz(nullable=False)
    finished_at: datetime | None = _timestamptz(nullable=True)  # null while it runs
    error: str | None = Field(default=None, sa_type=Text, nullable=True)  # one of ATTEMPT_ERRORS


class ModelResponse(Timestamped, table=True):
    """One Responses API response (background mode), stored under its ``response_id`` and tied to the attempt
    that requested it. ``history`` resumes the poll after a restart; ``response`` is the model's answer, set
    exactly when it completed. A ``response_id`` is stored once, so its tokens count once in the run's budget."""

    __tablename__ = "model_response"
    __table_args__ = (
        UniqueConstraint("response_id"),
        CheckConstraint("response_id <> ''", name="response_id_non_empty"),
        one_of("status", RESPONSE_STATUSES, "status"),
        CheckConstraint("(status = 'completed') = (response IS NOT NULL)", name="response_iff_completed"),
        *_non_negative("tokens_in", "tokens_out"),
    )

    id: int = id_field()  # set by the database at flush; never read before
    checker_run_attempt_id: int = fk_field("checker_run_attempt.id")
    response_id: str = Field(max_length=100)  # OpenAI's id: resp_...
    status: str = Field(default="queued", max_length=12, sa_column_kwargs={"server_default": "queued"})
    tokens_in: int = _counter(BigInteger)
    tokens_out: int = _counter(BigInteger)
    history: list[Any] | None = Field(
        default=None, sa_type=JSONB(none_as_null=True), nullable=True
    )  # messages that resume the poll
    response: list[Any] | None = Field(
        default=None, sa_type=JSONB(none_as_null=True), nullable=True
    )  # the model's response messages


class CheckerRunInput(Timestamped, table=True):
    """A file a run read, pinned to the blob and the parse it read (design D10)."""

    __tablename__ = "checker_run_input"
    __table_args__ = (
        ForeignKeyConstraint(["document_file_id", "blob_id"], ["document_file.id", "document_file.blob_id"]),
        ForeignKeyConstraint(["parse_run_id", "blob_id"], ["parse_run.id", "parse_run.blob_id"]),
    )

    checker_run_id: int = Field(foreign_key="checker_run.id", ondelete="RESTRICT", primary_key=True, sa_type=BigInteger)
    document_file_id: int = Field(primary_key=True, sa_type=BigInteger, index=True)
    blob_id: int = _bigint()
    parse_run_id: int = _bigint()


class Finding(Timestamped, table=True):
    """One thing a checker run flagged, as ``scripts/benchmark/findings.py`` emits it. Its writer maps an empty
    ``kind`` to ``other`` and gives the ICSARA chapter the finding is filed under (the checker's ``chapter``,
    numbered as ``observation.chapter_no``); neither is in the findings file's minimal format."""

    __tablename__ = "finding"
    __table_args__ = (
        UniqueConstraint("checker_run_id", "finding_key"),
        UniqueConstraint("id", "checker_run_id"),  # target of finding_match's composite key
        one_of("kind", FINDING_KINDS, "kind"),
        CheckConstraint("chapter_no <> ''", name="chapter_no_non_empty"),
        *_refs_well_formed("refs", 1, MAX_REFS),
        Index(None, "checker_run_id", "chapter_no"),
    )

    id: int = id_field()  # set by the database at flush; never read before
    checker_run_id: int = _leading_fk("checker_run.id")
    finding_key: str = Field(max_length=40)  # f1
    refs: list[str] = _text_array()
    summary: str = Field(sa_type=Text)  # the checker's own words
    kind: str = Field(max_length=30)
    chapter_no: str = Field(max_length=10)  # the ICSARA chapter, as observation.chapter_no prints it
    attributes: dict[str, Any] = jsonb_field()


class RunScore(Timestamped, table=True):
    """One scoring of a run against a gold set by one scorer version; a re-score is a new row."""

    __tablename__ = "run_score"
    __table_args__ = (
        UniqueConstraint("checker_run_id", "gold_set_id", "scorer_version"),
        UniqueConstraint("id", "checker_run_id", "gold_set_id"),  # target of finding_match's composite key
        *_non_negative("gold_total", "caught", "noise", "total_findings"),
        CheckConstraint("caught <= gold_total", name="caught_within_gold"),
        CheckConstraint("noise <= total_findings", name="noise_within_findings"),
    )

    id: int = id_field()  # set by the database at flush; never read before
    checker_run_id: int = _leading_fk("checker_run.id")
    gold_set_id: int = fk_field("gold_set.id")
    scorer_version: str = Field(max_length=40)
    gold_total: int = Field(sa_type=Integer)
    caught: int = Field(sa_type=Integer)
    noise: int = Field(sa_type=Integer)
    total_findings: int = Field(sa_type=Integer)
    scored_at: datetime = _timestamptz(nullable=False)


class FindingMatch(Timestamped, table=True):
    """A finding matched to a gold item in one score. Several may be credited to one item (SEA's observation
    split in parts); a repeat is kept with ``credited`` false and counts as noise."""

    __tablename__ = "finding_match"
    __table_args__ = (
        UniqueConstraint("run_score_id", "finding_id"),
        ForeignKeyConstraint(
            ["run_score_id", "checker_run_id", "gold_set_id"],
            ["run_score.id", "run_score.checker_run_id", "run_score.gold_set_id"],
        ),
        ForeignKeyConstraint(["finding_id", "checker_run_id"], ["finding.id", "finding.checker_run_id"]),
        ForeignKeyConstraint(["gold_item_id", "gold_set_id"], ["gold_item.id", "gold_item.gold_set_id"]),
        CheckConstraint("strength BETWEEN 1 AND 3", name="strength_range"),
    )

    id: int = id_field()  # set by the database at flush; never read before
    run_score_id: int = _bigint(index=False)  # the NK leads with it
    checker_run_id: int = _bigint(index=False)  # denormalised so the keys above can prove the pairing
    gold_set_id: int = _bigint(index=False)
    finding_id: int = _bigint()
    gold_item_id: int = _bigint()
    strength: int = Field(sa_type=SmallInteger)
    credited: bool = Field(sa_type=Boolean)
