"""The import runner on real PostGIS: batched upserts in parent-first order, counts, dry run, failures."""

import io
from collections.abc import Iterator

import pytest
from sqlalchemy import func, select
from sqlalchemy.engine import Engine
from sqlmodel import SQLModel, col

from hif_db.importing import ImportRunError, NoProvenance, TableCounts, run_import
from hif_db.service import DatabaseService
from tests.db.import_probe import (
    Child,
    ChildRepository,
    FakeAdapter,
    FakeRecorder,
    Parent,
    ParentRepository,
    child,
    parent,
    record,
)
from tests.db.probe import ProbeBase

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


def test_provenance_is_told_each_step_in_its_own_transaction(db: DatabaseService) -> None:
    recorder = FakeRecorder()

    run_import(db, _source(), ORDER, batch_size=2, provenance=recorder, out=io.StringIO())

    assert recorder.calls == [
        ("start", ("fake-source", "1", True)),
        ("record", (7, ["p1", "p2"], True)),
        ("record", (7, ["p3"], True)),
        ("finish", (7, (6, 0, 0, 0), None, True)),
    ]


def test_a_failing_batch_stops_the_run_keeps_earlier_batches_and_is_recorded(db: DatabaseService) -> None:
    recorder = FakeRecorder()
    bad = parent("p3", "Tres")
    bad.name = None  # type: ignore[assignment]  # NOT NULL: the database rejects the second batch
    adapter = FakeAdapter([record("p1", parent("p1", "Uno")), record("p2", parent("p2", "Dos")), record("p3", bad)])

    with pytest.raises(ImportRunError, match="batch 2") as caught:
        run_import(db, adapter, ORDER, batch_size=2, provenance=recorder, out=io.StringIO())

    assert _count(db, Parent) == 2  # batch 1 was committed; batch 2 rolled back
    assert caught.value.report.tables["import_parent"].inserted == 2
    kind, (run_id, _, error, in_tx) = recorder.calls[-1]
    assert (kind, run_id, in_tx) == ("finish", 7, True)
    assert error is caught.value.__cause__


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
