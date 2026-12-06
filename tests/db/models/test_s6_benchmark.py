"""S6 (HIF-65): benchmark cases, gold sets, checker runs, findings and scores (design §5.9). Every natural key,
CHECK and composite foreign key rejects a bad row on real Postgres, and each table takes a valid row.
Synthetic data only: no SEA observation text."""

from datetime import UTC, datetime, timedelta
from typing import Any

import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session
from sqlmodel import col

from hif_db.models import (
    BenchmarkCase,
    Blob,
    Checker,
    CheckerRun,
    CheckerRunAttempt,
    CheckerRunInput,
    DataSource,
    Expediente,
    Finding,
    FindingMatch,
    GoldItem,
    GoldLink,
    GoldSet,
    ModelResponse,
    Project,
    RunScore,
)
from tests.db.models.test_document_text import file_of, run, stored_blob
from tests.db.models.test_s5_evaluation import rejects

SHA = "a" * 64
NOW = datetime(2026, 12, 6, 9, 0, tzinfo=UTC)


def saved[T](session: Session, row: T) -> T:
    session.add(row)
    session.flush()
    return row


@pytest.fixture
def expediente(session: Session) -> Expediente:
    project = saved(session, Project(key="seia:9", name="Synthetic"))
    return saved(session, Expediente(project_id=project.id, seia_id=9, name="Synthetic DIA"))


@pytest.fixture
def case(session: Session, expediente: Expediente) -> BenchmarkCase:
    return saved(
        session, BenchmarkCase(slug="synthetic", expediente_id=expediente.id, title="Synthetic", role="positive")
    )


@pytest.fixture
def gold_set(session: Session, case: BenchmarkCase) -> GoldSet:
    source = saved(session, DataSource(slug="synthetic-gold", title="Synthetic gold", kind="gold"))
    return saved(session, _gold_set(case, source.id, version=1))


def _gold_set(case: BenchmarkCase, data_source_id: int, **kw: Any) -> GoldSet:
    values: dict[str, Any] = {
        "slug": "syn-icsara1",
        "version": 1,
        "benchmark_case_id": case.id,
        "task": "detectability",
        "source_path": "gold/syn.csv",
        "source_sha256": SHA,
        "data_source_id": data_source_id,
    } | kw
    return GoldSet(**values)


def item(gold_set: GoldSet, key: str = "R1-C1-001", **kw: Any) -> GoldItem:
    values: dict[str, Any] = {
        "gold_set_id": gold_set.id,
        "item_key": key,
        "chapter_no": "1",
        "label": "pre_filing_detectable",
        "kind": "other",
        "evidence_refs": ["dia-cap1#1.5.1"],
        "confidence": "high",
        "passes": "agreed",
    } | kw
    return GoldItem(**values)


@pytest.fixture
def checker_run(session: Session, expediente: Expediente) -> CheckerRun:
    checker = saved(session, Checker(slug="seia-evaluator", version="1", description="Synthetic"))
    return saved(session, CheckerRun(checker_id=checker.id, expediente_id=expediente.id, model="model-x"))


def finding(run: CheckerRun, key: str = "f1", **kw: Any) -> Finding:
    values: dict[str, Any] = {
        "checker_run_id": run.id,
        "finding_key": key,
        "refs": ["dia-cap1#1.5.1"],
        "summary": "Synthetic finding",
        "kind": "internal_contradiction",
        "chapter_no": "1",
    } | kw
    return Finding(**values)


def score(run: CheckerRun, gold_set: GoldSet, version: str = "1", **kw: Any) -> RunScore:
    values: dict[str, Any] = {
        "checker_run_id": run.id,
        "gold_set_id": gold_set.id,
        "scorer_version": version,
        "gold_total": 2,
        "caught": 1,
        "noise": 1,
        "total_findings": 2,
    } | kw
    return RunScore(**values)


def test_benchmark_case_slug_and_role(session: Session, case: BenchmarkCase, expediente: Expediente) -> None:
    rejects(session, BenchmarkCase(slug="synthetic", expediente_id=expediente.id, title="Dup", role="positive"))
    rejects(session, BenchmarkCase(slug="other", expediente_id=expediente.id, title="Bad", role="maybe"))


def test_gold_set_versions_and_vocabulary(session: Session, gold_set: GoldSet, case: BenchmarkCase) -> None:
    saved(session, _gold_set(case, gold_set.data_source_id, version=2))
    rejects(session, _gold_set(case, gold_set.data_source_id, version=1))
    rejects(session, _gold_set(case, gold_set.data_source_id, version=3, task="vibes"))
    rejects(session, _gold_set(case, gold_set.data_source_id, version=4, source_sha256="nothex"))
    rejects(session, _gold_set(case, gold_set.data_source_id, version=0))


def test_gold_item_keys_and_label_kind_rule(session: Session, gold_set: GoldSet) -> None:
    saved(session, item(gold_set))
    saved(session, item(gold_set, "R1-C1-002", label="expert_judgement", kind=None, evidence_refs=[]))
    rejects(session, item(gold_set))  # NK (gold_set_id, item_key)
    rejects(session, item(gold_set, "R1-C1-003", kind=None))  # detectable needs a kind
    rejects(session, item(gold_set, "R1-C1-004", label="expert_judgement"))  # judgement has none
    rejects(session, item(gold_set, "R1-C1-005", kind="vibes"))
    rejects(session, item(gold_set, "R1-C1-006", confidence="certain"))
    rejects(session, item(gold_set, "R1-C1-007", passes="guessed"))


def test_gold_link_natural_key(session: Session, gold_set: GoldSet) -> None:
    child = saved(session, item(gold_set, "R2-C1-1.1"))

    def link(**kw: Any) -> GoldLink:
        values: dict[str, Any] = {
            "gold_item_id": child.id,
            "relation": "parent_observation",
            "target_type": "observation",
            "target_key": "R1-C1-001",
            "strength": "exact",
        } | kw
        return GoldLink(**values)

    saved(session, link())
    rejects(session, link())
    rejects(session, link(target_key="R1-C1-002", relation="likes"))
    rejects(session, link(target_key="R1-C1-003", strength="loose"))


def test_checker_run_status_needs_findings_hash_only_when_succeeded(
    session: Session, checker_run: CheckerRun, expediente: Expediente
) -> None:
    assert checker_run.status == "queued"
    checker_run.status = "succeeded"
    checker_run.findings_sha256 = SHA
    session.flush()

    base: dict[str, Any] = {"checker_id": checker_run.checker_id, "expediente_id": expediente.id, "model": "model-x"}
    rejects(session, CheckerRun(**base, status="succeeded"))  # no findings hash
    rejects(session, CheckerRun(**base, status="failed", findings_sha256=SHA))
    rejects(session, CheckerRun(**base, status="paused"))
    rejects(session, CheckerRun(**base, tokens_in=-1))
    rejects(session, Checker(slug="seia-evaluator", version="1", description="Dup"))


def _attempt(run: CheckerRun, no: int, **kw: Any) -> CheckerRunAttempt:
    values: dict[str, Any] = {
        "checker_run_id": run.id,
        "attempt_no": no,
        "started_at": NOW,
        "lease_until": NOW + timedelta(minutes=5),
        "lease_owner": "worker-1",
    } | kw
    return CheckerRunAttempt(**values)


def test_one_unfinished_attempt_holds_the_lease(session: Session, checker_run: CheckerRun) -> None:
    def attempt(no: int, **kw: Any) -> CheckerRunAttempt:
        return _attempt(checker_run, no, **kw)

    first = saved(session, attempt(1))
    rejects(session, attempt(2))  # the first still holds the lease
    first.finished_at = NOW + timedelta(minutes=1)
    first.error = "run_timeout"
    session.flush()
    saved(session, attempt(2))
    rejects(session, attempt(2))  # NK (checker_run_id, attempt_no)
    rejects(session, attempt(0))
    rejects(session, attempt(3, finished_at=NOW - timedelta(minutes=1)))
    rejects(session, attempt(4, error="unfinished but failed"))


def test_checker_run_belongs_to_one_owner(session: Session, checker_run: CheckerRun, expediente: Expediente) -> None:
    pre_filing = saved(
        session, CheckerRun(checker_id=checker_run.checker_id, project_id=expediente.project_id, model="m")
    )
    assert pre_filing.expediente_id is None
    both: dict[str, Any] = {"project_id": expediente.project_id, "expediente_id": expediente.id}
    rejects(session, CheckerRun(checker_id=checker_run.checker_id, model="m", **both))
    rejects(session, CheckerRun(checker_id=checker_run.checker_id, model="m"))  # no owner


def test_checker_run_cancelled_budget_and_summary(session: Session, checker_run: CheckerRun) -> None:
    session.refresh(checker_run)
    assert checker_run.token_budget == 3_000_000  # the server default
    checker_run.status = "cancelled"
    checker_run.summary = "Synthetic two-sentence synthesis."
    session.flush()
    base: dict[str, Any] = {"checker_id": checker_run.checker_id, "expediente_id": checker_run.expediente_id}
    rejects(session, CheckerRun(**base, model="m", token_budget=-1))
    rejects(session, CheckerRun(**base, model="m", token_budget=0))


def test_attempt_records_its_lease_owner_and_a_known_error(session: Session, checker_run: CheckerRun) -> None:
    done = {"finished_at": NOW + timedelta(minutes=1)}
    saved(session, _attempt(checker_run, 1, error="budget_exceeded", **done))
    saved(session, _attempt(checker_run, 2, error="released", **done))
    rejects(session, _attempt(checker_run, 3, error="TimeoutError", **done))  # not an evaluator code
    rejects(session, _attempt(checker_run, 3, lease_owner=""))
    rejects(session, _attempt(checker_run, 3, lease_owner=None))


def test_model_response_is_stored_once_under_its_response_id(session: Session, checker_run: CheckerRun) -> None:
    owner = saved(session, _attempt(checker_run, 1))

    def response(response_id: str = "resp_1", **kw: Any) -> ModelResponse:
        return ModelResponse(checker_run_attempt_id=owner.id, response_id=response_id, **kw)

    pending = saved(session, response(history=[{"kind": "request"}]))
    assert pending.status == "queued"
    pending.status, pending.response = "completed", [{"kind": "response"}]
    pending.tokens_in, pending.tokens_out = 251_000, 16_400
    session.flush()
    rejects(session, response())  # response_id duplicated
    rejects(session, response(""))
    rejects(session, response("resp_2", status="done"))
    rejects(session, response("resp_3", status="completed"))  # completed with no response
    rejects(session, response("resp_4", response=[{"kind": "response"}]))  # a response before it completed
    rejects(session, response("resp_5", tokens_in=-1))
    rejects(session, ModelResponse(checker_run_attempt_id=owner.id + 1000, response_id="resp_6"))  # no attempt


def test_finding_refs_one_to_five_and_kind(session: Session, checker_run: CheckerRun) -> None:
    saved(session, finding(checker_run, refs=["a#1", "b#2", "c#3", "d#4", "e#5"]))
    rejects(session, finding(checker_run))  # NK (checker_run_id, finding_key): f1 again
    rejects(session, finding(checker_run, "f2", refs=[]))
    rejects(session, finding(checker_run, "f3", refs=["a", "b", "c", "d", "e", "f"]))
    rejects(session, finding(checker_run, "f4", refs=[""]))
    rejects(session, finding(checker_run, "f5", kind="vibes"))
    rejects(session, finding(checker_run, "f6", chapter_no=""))


def test_run_score_rescoring_adds_a_row_and_counts_are_consistent(
    session: Session, checker_run: CheckerRun, gold_set: GoldSet
) -> None:
    saved(session, score(checker_run, gold_set, "1"))
    saved(session, score(checker_run, gold_set, "2"))
    rejects(session, score(checker_run, gold_set, "1"))
    rejects(session, score(checker_run, gold_set, "3", caught=3))  # more caught than gold
    rejects(session, score(checker_run, gold_set, "4", noise=3))  # more noise than findings
    rejects(session, score(checker_run, gold_set, "5", gold_total=-1, caught=0))
    versions = session.scalars(
        select(col(RunScore.scorer_version)).where(col(RunScore.checker_run_id) == checker_run.id)
    )
    assert sorted(versions) == ["1", "2"]


def test_finding_match_credits_several_findings_to_one_gold_item(
    session: Session, checker_run: CheckerRun, gold_set: GoldSet, expediente: Expediente
) -> None:
    gold = saved(session, item(gold_set))
    f1, f2, f3 = (saved(session, finding(checker_run, k)) for k in ("f1", "f2", "f3"))
    s = saved(session, score(checker_run, gold_set, gold_total=1, caught=1, noise=1, total_findings=3))

    def match(f: Finding, credited: bool, **kw: Any) -> FindingMatch:
        values: dict[str, Any] = {
            "run_score_id": s.id,
            "checker_run_id": checker_run.id,
            "gold_set_id": gold_set.id,
            "finding_id": f.id,
            "gold_item_id": gold.id,
            "strength": 2,
            "credited": credited,
        } | kw
        return FindingMatch(**values)

    saved(session, match(f1, True))
    saved(session, match(f2, True))  # one observation split in two findings: both credited
    saved(session, match(f3, False))  # a repeat: kept, as noise
    rejects(session, match(f1, False))  # NK (run_score_id, finding_id)

    other = saved(session, CheckerRun(checker_id=checker_run.checker_id, expediente_id=expediente.id, model="m"))
    stray = saved(session, finding(other, "f1"))
    rejects(session, match(stray, True))  # a finding of another run
    rejects(session, match(f1, True, strength=4))


def test_checker_run_input_pins_file_blob_and_parse_run(
    session: Session, checker_run: CheckerRun, expediente: Expediente
) -> None:
    blob = stored_blob(session, "a")
    other: Blob = stored_blob(session, "b")
    file = file_of(session, expediente, "evaluacion/1", blob)
    parsed = saved(session, run(blob.id))
    other_parse = saved(session, run(other.id))

    saved(
        session,
        CheckerRunInput(
            checker_run_id=checker_run.id, document_file_id=file.id, blob_id=blob.id, parse_run_id=parsed.id
        ),
    )
    file2 = file_of(session, expediente, "evaluacion/2", blob)
    rejects(  # the parse run read other bytes than the file holds
        session,
        CheckerRunInput(
            checker_run_id=checker_run.id, document_file_id=file2.id, blob_id=blob.id, parse_run_id=other_parse.id
        ),
    )
    rejects(  # the file does not hold that blob
        session,
        CheckerRunInput(
            checker_run_id=checker_run.id, document_file_id=file2.id, blob_id=other.id, parse_run_id=other_parse.id
        ),
    )
