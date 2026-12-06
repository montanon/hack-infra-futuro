"""The import runner on real PostGIS: batched upserts in parent-first order, counts, dry run, failures."""

import io
from collections.abc import Iterator

import pytest
from sqlalchemy import func, select
from sqlalchemy.engine import Engine
from sqlmodel import SQLModel, col

from hif_db.importing import Derived, ImportRunError, NoProvenance, TableCounts, by_dependency, run_import
from hif_db.service import DatabaseService
from tests.db.import_probe import (
    Child,
    ChildRepository,
    DerivingAdapter,
    EggRepository,
    ExplodingAdapter,
    FakeAdapter,
    FakeRecorder,
    HenRepository,
    Parent,
    ParentRepository,
    child,
    family,
    parent,
    record,
)
from tests.db.probe import ProbeBase, UnhashedProbe

ORDER = (ParentRepository, ChildRepository)


@pytest.fixture
def db(engine: Engine) -> Iterator[DatabaseService]:
    """Real, committed probe tables: the runner commits batch by batch."""
    ProbeBase.metadata.drop_all(engine)
    ProbeBase.metadata.create_all(engine)
    try:
        yield DatabaseService(engine=engine)
    finally:
        ProbeBase.metadata.drop_all(engine)


def _count(db: DatabaseService, model: type[SQLModel]) -> int:
    with db.read() as s:
        return s.scalar(select(func.count()).select_from(model)) or 0


def _source() -> FakeAdapter:
    return FakeAdapter(
        [
            record("p1", parent("p1", "Uno"), child("p1", "a"), child("p1", "b")),
            record("p2", parent("p2", "Dos"), child("p2", "a")),
            record("p3", parent("p3", "Tres")),
        ]
    )


def test_first_run_inserts_everything_parents_first(db: DatabaseService) -> None:
    report = run_import(db, _source(), ORDER, batch_size=2, out=io.StringIO())

    assert report.tables == {
        "import_parent": TableCounts(inserted=3, updated=0, unchanged=0, rejected=0),
        "import_child": TableCounts(inserted=3, updated=0, unchanged=0, rejected=0),
    }
    assert _count(db, Parent) == 3
    assert _count(db, Child) == 3


def test_rerunning_an_unchanged_source_changes_nothing(db: DatabaseService) -> None:
    run_import(db, _source(), ORDER, out=io.StringIO())

    again = run_import(db, _source(), ORDER, out=io.StringIO())

    assert again.tables == {
        "import_parent": TableCounts(inserted=0, updated=0, unchanged=3, rejected=0),
        "import_child": TableCounts(inserted=0, updated=0, unchanged=3, rejected=0),
    }


def test_a_changed_row_counts_as_updated(db: DatabaseService) -> None:
    run_import(db, _source(), ORDER, out=io.StringIO())
    changed = FakeAdapter([record("p1", parent("p1", "Uno bis"))])

    report = run_import(db, changed, ORDER, out=io.StringIO())

    assert report.tables["import_parent"] == TableCounts(inserted=0, updated=1, unchanged=0, rejected=0)


def test_resolve_fills_foreign_keys_and_its_drops_count_as_rejected(db: DatabaseService) -> None:
    adapter = FakeAdapter([record("p1", parent("p1", "Uno"), child("p1", "a"), child("ghost", "x"))])

    report = run_import(db, adapter, ORDER, out=io.StringIO())

    assert report.tables["import_child"] == TableCounts(inserted=1, updated=0, unchanged=0, rejected=1)
    with db.read() as s:
        stored = s.scalars(select(Child)).one()
        assert stored.parent_id == s.scalars(select(col(Parent.id))).one()
    assert adapter.resolved == [("Parent", 1), ("Child", 2)]  # parents are written before children resolve


def test_dry_run_counts_the_same_and_writes_nothing(db: DatabaseService) -> None:
    recorder = FakeRecorder()

    report = run_import(db, _source(), ORDER, batch_size=2, dry_run=True, provenance=recorder, out=io.StringIO())

    assert report.dry_run
    assert report.tables["import_parent"].inserted == 3
    assert report.tables["import_child"].inserted == 3  # children resolved against the uncommitted parents
    assert _count(db, Parent) == 0
    assert _count(db, Child) == 0
    assert recorder.calls == []  # nothing is recorded for a run that wrote nothing
    assert _provenance_rows(db) == {}


def _provenance_rows(db: DatabaseService) -> dict[str, str]:
    with db.read() as s:
        return {p.source_ref: p.name for p in s.scalars(select(UnhashedProbe))}


def test_provenance_is_told_each_step_and_its_writes_are_committed(db: DatabaseService) -> None:
    recorder = FakeRecorder()

    run_import(db, _source(), ORDER, batch_size=2, provenance=recorder, out=io.StringIO())

    assert recorder.calls == [
        ("start", ("fake-source", "1")),
        ("record", (7, ["p1", "p2"])),
        ("record", (7, ["p3"])),
        ("finish", (7, (6, 0, 0, 0), None)),
    ]
    assert _provenance_rows(db) == {"run": "ok", "batch:p1,p2": "recorded", "batch:p3": "recorded"}


def test_a_failing_batch_stops_the_run_keeps_earlier_batches_and_is_recorded(db: DatabaseService) -> None:
    recorder = FakeRecorder()
    bad = parent("p3", "Tres")
    bad.name = None  # type: ignore[assignment]  # NOT NULL: the database rejects the second batch
    adapter = FakeAdapter([record("p1", parent("p1", "Uno")), record("p2", parent("p2", "Dos")), record("p3", bad)])
    out = io.StringIO()

    with pytest.raises(ImportRunError, match="batch 2") as caught:
        run_import(db, adapter, ORDER, batch_size=2, provenance=recorder, out=out)

    assert _count(db, Parent) == 2  # batch 1 was committed; batch 2 rolled back
    assert caught.value.report.tables["import_parent"].inserted == 2
    # The run's start and finish committed on their own; the failed batch's record rolled back with it.
    assert _provenance_rows(db) == {"run": "failed", "batch:p1,p2": "recorded"}
    assert recorder.calls[-1][1][2] is caught.value.__cause__
    assert "import_parent" in out.getvalue()  # the partial report is printed too


def test_an_adapter_that_fails_while_reading_is_a_recorded_failure(db: DatabaseService) -> None:
    recorder = FakeRecorder()
    adapter = ExplodingAdapter([record("p1", parent("p1", "Uno")), record("p2", parent("p2", "Dos"))], good=2)

    with pytest.raises(ImportRunError, match=r"batch 2.*end of file") as caught:
        run_import(db, adapter, ORDER, batch_size=2, provenance=recorder, out=io.StringIO())

    assert isinstance(caught.value.__cause__, OSError)
    assert caught.value.report.tables["import_parent"].inserted == 2
    assert _provenance_rows(db)["run"] == "failed"


def test_a_failure_to_record_the_finish_keeps_the_original_error(db: DatabaseService) -> None:
    recorder = FakeRecorder(fail_on_finish=True)
    bad = parent("p1", "Uno")
    bad.name = None  # type: ignore[assignment]  # NOT NULL

    with pytest.raises(ImportRunError, match="batch 1") as caught:
        run_import(db, FakeAdapter([record("p1", bad)]), ORDER, provenance=recorder, out=io.StringIO())

    assert any("provenance is down" in note for note in caught.value.__notes__)


def test_a_failure_to_record_a_successful_finish_is_an_import_error(db: DatabaseService) -> None:
    with pytest.raises(ImportRunError, match="finish") as caught:
        run_import(db, _source(), ORDER, provenance=FakeRecorder(fail_on_finish=True), out=io.StringIO())

    assert caught.value.report.tables["import_parent"].inserted == 3


def test_a_failing_dry_run_writes_nothing(db: DatabaseService) -> None:
    bad = parent("p3", "Tres")
    bad.name = None  # type: ignore[assignment]  # NOT NULL
    adapter = FakeAdapter([record("p1", parent("p1", "Uno")), record("p3", bad)])

    with pytest.raises(ImportRunError, match="batch 2"):
        run_import(db, adapter, ORDER, batch_size=1, dry_run=True, out=io.StringIO())

    assert _count(db, Parent) == 0


def test_records_sharing_a_parent_in_one_batch_load_it_once(db: DatabaseService) -> None:
    """Two expedientes in one comuna both carry the comuna row: the batch must not fail on it."""
    shared = [
        record("c1", parent("shared", "Santiago"), child("shared", "a")),
        record("c2", parent("shared", "Santiago"), child("shared", "b")),
    ]

    report = run_import(db, FakeAdapter(shared), ORDER, batch_size=10, out=io.StringIO())

    assert report.tables["import_parent"] == TableCounts(inserted=1, duplicates=1)
    assert report.tables["import_child"] == TableCounts(inserted=2)
    assert _count(db, Parent) == 1


def test_the_last_of_two_rows_with_one_key_wins(db: DatabaseService) -> None:
    rows = [record("a", parent("k", "first")), record("b", parent("k", "second"))]

    run_import(db, FakeAdapter(rows), ORDER, out=io.StringIO())

    with db.read() as s:
        assert s.scalars(select(col(Parent.name))).one() == "second"


def test_a_row_with_no_repository_is_refused_before_anything_is_written(db: DatabaseService) -> None:
    adapter = FakeAdapter([record("p1", parent("p1", "Uno"), child("p1", "a"))])

    with pytest.raises(ImportRunError, match="Child"):
        run_import(db, adapter, (ParentRepository,), out=io.StringIO())

    assert _count(db, Parent) == 0


def test_the_report_is_printed_per_table(db: DatabaseService) -> None:
    out = io.StringIO()

    run_import(db, _source(), ORDER, dry_run=True, out=out)

    text = out.getvalue()
    assert "dry run" in text
    assert "import_parent" in text
    assert "import_child" in text
    assert "inserted" in text


def test_an_empty_source_reports_zero_per_table(db: DatabaseService) -> None:
    report = run_import(db, FakeAdapter([]), ORDER, provenance=NoProvenance(), out=io.StringIO())

    assert report.totals() == (0, 0, 0, 0)


def test_batch_size_must_be_positive(db: DatabaseService) -> None:
    with pytest.raises(ValueError, match="batch_size"):
        run_import(db, _source(), ORDER, batch_size=0, out=io.StringIO())


# ── derive: rows keyed by their parents' generated ids ──────────────────────────


def test_derived_children_get_their_parents_ids(db: DatabaseService) -> None:
    adapter = DerivingAdapter([family("p1", "a", "b"), family("p2", "a")])

    report = run_import(db, adapter, ORDER, out=io.StringIO())

    assert report.tables["import_child"] == TableCounts(inserted=3)
    with db.read() as s:
        pairs = s.execute(select(col(Parent.ref), col(Child.label)).join(Child, col(Child.parent_id) == col(Parent.id)))
        assert sorted((ref, label) for ref, label in pairs) == [("p1", "a"), ("p1", "b"), ("p2", "a")]


def test_a_derived_child_without_its_parent_is_rejected(db: DatabaseService) -> None:
    adapter = DerivingAdapter([family("p1", "a"), family("orphan", "x", "y", with_parent=False)])

    report = run_import(db, adapter, ORDER, out=io.StringIO())

    assert report.tables["import_child"] == TableCounts(inserted=1, rejected=2)


def test_a_rerun_of_derived_rows_changes_nothing(db: DatabaseService) -> None:
    run_import(db, DerivingAdapter([family("p1", "a", "b")]), ORDER, out=io.StringIO())

    again = run_import(db, DerivingAdapter([family("p1", "a", "b")]), ORDER, out=io.StringIO())

    assert again.totals() == (0, 0, 3, 0)


def test_provenance_is_told_which_record_each_derived_row_came_from(db: DatabaseService) -> None:
    recorder = FakeRecorder()

    run_import(
        db, DerivingAdapter([family("p1", "a", "b"), family("p2", "a")]), ORDER, provenance=recorder, out=io.StringIO()
    )

    told = sorted((origin, row.label) for origin, row in recorder.derived if isinstance(row, Child))
    assert told == [("p1", "a"), ("p1", "b"), ("p2", "a")]


def test_derived_origins_must_match_its_rows_one_to_one() -> None:
    with pytest.raises(ValueError, match="2 rows but 1 origins"):
        Derived([child("p1", "a"), child("p1", "b")], origins=["p1"])


def test_a_failure_while_deriving_rolls_back_the_whole_batch(db: DatabaseService) -> None:
    adapter = DerivingAdapter([family("p1", "a")], fail_deriving=True)

    with pytest.raises(ImportRunError, match="cannot read the children"):
        run_import(db, adapter, ORDER, out=io.StringIO())

    assert (_count(db, Parent), _count(db, Child)) == (0, 0)  # the parents went with their children


# ── table order ─────────────────────────────────────────────────────────────────


def test_tables_load_parents_first_whatever_order_they_are_given(db: DatabaseService) -> None:
    report = run_import(db, _source(), (ChildRepository, ParentRepository), out=io.StringIO())

    assert list(report.tables) == ["import_parent", "import_child"]
    assert report.tables["import_child"].rejected == 0


def test_tables_that_reference_each_other_are_refused() -> None:
    with pytest.raises(TypeError, match="cycle"):
        by_dependency((EggRepository, HenRepository))
