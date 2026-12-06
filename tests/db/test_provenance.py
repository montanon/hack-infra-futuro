"""The real provenance recorder, through the import runner on real PostGIS (HIF-86). Synthetic sources only."""

import io
from collections.abc import Iterator

import pytest
from sqlalchemy import delete, func, select, update
from sqlalchemy.engine import Engine
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from sqlmodel import SQLModel, col

from hif_db.importing import ImportRunError, SourceRecord, run_import
from hif_db.models import Comuna, ComunaAlias, DataSource, ImportRun, Region, SourceRecordEntity
from hif_db.models import SourceRecord as StoredRecord
from hif_db.provenance import DbProvenance, entity_key, payload_sha256
from hif_db.repositories import ComunaAliasRepository
from hif_db.service import DatabaseService
from tests.db.import_probe import ChildRepository, ExplodingAdapter, FakeAdapter, ParentRepository, child, parent
from tests.db.probe import ProbeBase

ORDER = (ParentRepository, ChildRepository)


def info(licence: str = "CC0-1.0", slug: str = "fake-source") -> DataSource:
    return DataSource(slug=slug, title="Fake source", kind="file", publisher="Nobody", licence=licence)


@pytest.fixture
def db(engine: Engine) -> Iterator[DatabaseService]:
    """Committed probe and provenance rows: the runner commits batch by batch; both are wiped after."""
    ProbeBase.metadata.drop_all(engine)
    ProbeBase.metadata.create_all(engine)
    service = DatabaseService(engine=engine)
    try:
        yield service
    finally:
        ProbeBase.metadata.drop_all(engine)
        with service.transaction() as s:
            for model in (SourceRecordEntity, StoredRecord, ImportRun, DataSource):
                s.execute(delete(model))


def rec(ref: str, *rows: SQLModel, **payload: str) -> SourceRecord:
    return SourceRecord(source_ref=ref, payload={"ref": ref, **payload}, rows=rows, redacted_fields=("titular_rut",))


def source() -> FakeAdapter:
    return FakeAdapter(
        [rec("p1", parent("p1", "Uno"), child("p1", "a"), child("p1", "b")), rec("p2", parent("p2", "Dos"))]
    )


def load(db: DatabaseService, adapter: FakeAdapter, source: DataSource | None = None) -> None:
    recorder = DbProvenance(source or info(), ORDER)
    run_import(db, adapter, ORDER, batch_size=1, provenance=recorder, out=io.StringIO())


def runs(s: Session) -> list[ImportRun]:
    return list(s.scalars(select(ImportRun).order_by(col(ImportRun.id))))


def test_a_run_records_its_source_run_records_and_rows(db: DatabaseService) -> None:
    load(db, source())
    with db.read() as s:
        src = s.scalars(select(DataSource)).one()
        assert (src.slug, src.title, src.licence) == ("fake-source", "Fake source", "CC0-1.0")
        (run,) = runs(s)
        assert (run.status, run.adapter_version, run.error) == ("ok", "1", None)
        assert (run.inserted, run.updated, run.unchanged, run.rejected) == (4, 0, 0, 0)
        assert run.finished_at is not None
        assert run.finished_at >= run.started_at
        stored = {r.source_ref: r for r in s.scalars(select(StoredRecord))}
        assert set(stored) == {"p1", "p2"}
        assert stored["p1"].payload == {"ref": "p1"}
        assert stored["p1"].redacted_fields == ["titular_rut"]
        assert stored["p1"].payload_sha256 == payload_sha256({"ref": "p1"}, ["titular_rut"])
        assert stored["p1"].first_run_id == stored["p1"].last_run_id == run.id
        links = s.execute(
            select(
                col(StoredRecord.source_ref), col(SourceRecordEntity.entity_type), col(SourceRecordEntity.entity_key)
            ).join(StoredRecord, col(StoredRecord.id) == col(SourceRecordEntity.source_record_id))
        )
        assert {tuple(row) for row in links} == {
            ("p1", "import_parent", '["p1"]'),
            ("p1", "import_child", '["p1","a"]'),
            ("p1", "import_child", '["p1","b"]'),
            ("p2", "import_parent", '["p2"]'),
        }


def test_a_rerun_keeps_the_first_run_and_adds_no_links(db: DatabaseService) -> None:
    load(db, source())
    load(db, source())
    with db.read() as s:
        first, second = runs(s)
        assert (second.inserted, second.unchanged) == (0, 4)
        for r in s.scalars(select(StoredRecord)):
            assert (r.first_run_id, r.last_run_id) == (first.id, second.id)
        assert len(s.scalars(select(SourceRecordEntity)).all()) == 4
        assert len(s.scalars(select(DataSource)).all()) == 1


def test_a_changed_payload_and_attribution_are_updated(db: DatabaseService) -> None:
    load(db, source())
    changed = FakeAdapter([rec("p1", parent("p1", "Uno"), note="revised")])
    load(db, changed, info(licence="CC-BY-4.0"))
    with db.read() as s:
        assert s.scalars(select(DataSource)).one().licence == "CC-BY-4.0"
        p1 = s.scalars(select(StoredRecord).where(col(StoredRecord.source_ref) == "p1")).one()
        assert p1.payload == {"ref": "p1", "note": "revised"}
        assert p1.payload_sha256 == payload_sha256({"note": "revised", "ref": "p1"}, ["titular_rut"])


def test_a_failed_batch_leaves_no_record_and_the_run_is_failed(db: DatabaseService) -> None:
    with pytest.raises(ImportRunError):
        load(db, ExplodingAdapter(source().records_, good=1))
    with db.read() as s:
        (run,) = runs(s)
        assert run.status == "failed"
        assert run.error is not None
        assert "unexpected end of file" in run.error
        assert run.inserted == 3  # the committed first batch: one parent, two children
        assert [r.source_ref for r in s.scalars(select(StoredRecord))] == ["p1"]


def test_record_before_start_is_refused(session: Session) -> None:
    with pytest.raises(RuntimeError, match="start_run"):
        DbProvenance(info(), ORDER).record(session, 1, [])


def test_payload_hash_ignores_key_order_and_sees_redaction() -> None:
    assert payload_sha256({"a": 1, "b": "ñ"}) == payload_sha256({"b": "ñ", "a": 1})
    assert payload_sha256({"a": 1}) != payload_sha256({"a": 2})
    assert payload_sha256({"a": 1}, ["x", "y"]) == payload_sha256({"a": 1}, ["y", "x"])
    assert payload_sha256({"a": 1}) != payload_sha256({"a": 1}, ["rut"])


def test_entity_keys_keep_nulls_and_never_collide() -> None:
    assert entity_key(["a|b", "c"]) != entity_key(["a", "b|c"])
    assert entity_key(["2026-09-18", None]) == '["2026-09-18",null]'
    assert entity_key(["01101"]) == '["01101"]'


def _links(db: DatabaseService) -> set[tuple[str, str, str]]:
    with db.read() as s:
        rows = s.execute(
            select(
                col(StoredRecord.source_ref), col(SourceRecordEntity.entity_type), col(SourceRecordEntity.entity_key)
            ).join(StoredRecord, col(StoredRecord.id) == col(SourceRecordEntity.source_record_id))
        )
        return {(ref, table, key) for ref, table, key in rows}


def test_a_rejected_row_gets_no_link(db: DatabaseService) -> None:
    load(db, FakeAdapter([rec("orphan", child("nobody", "x")), rec("p1", parent("p1", "Uno"))]))
    assert _links(db) == {("p1", "import_parent", '["p1"]')}


def test_a_record_repeated_in_a_batch_links_the_rows_of_every_copy(db: DatabaseService) -> None:
    adapter = FakeAdapter([rec("p1", parent("p1", "Uno")), rec("p1", parent("p9", "Nueve"), note="second")])
    run_import(db, adapter, ORDER, batch_size=2, provenance=DbProvenance(info(), ORDER), out=io.StringIO())
    assert _links(db) == {("p1", "import_parent", '["p1"]'), ("p1", "import_parent", '["p9"]')}
    with db.read() as s:
        assert s.scalars(select(StoredRecord)).one().payload == {"ref": "p1", "note": "second"}


def test_derived_rows_are_linked_to_their_record(db: DatabaseService) -> None:
    load(db, source())
    with db.transaction() as s:
        run = runs(s)[0]
        recorder = DbProvenance(info(), ORDER)
        recorder.start_run(s, "fake-source", "1")
        recorder.record(s, run.id, [rec("p2")], derived=[("p2", child("p1", "a")), ("p2", child("p1", "zz"))])
    assert ("p2", "import_child", '["p1","a"]') in _links(db)
    assert ("p2", "import_child", '["p1","zz"]') not in _links(db)  # never written: no link


def test_a_reseen_record_is_no_longer_gone(db: DatabaseService) -> None:
    load(db, source())
    with db.transaction() as s:
        s.execute(update(StoredRecord).values(gone_at=func.now()))
    load(db, source())
    with db.read() as s:
        assert all(r.gone_at is None for r in s.scalars(select(StoredRecord)))


def test_a_newly_redacted_field_is_stored(db: DatabaseService) -> None:
    load(db, source())
    redacted = SourceRecord(
        source_ref="p2", payload={"ref": "p2"}, rows=(parent("p2", "Dos"),), redacted_fields=("titular_rut", "email")
    )
    load(db, FakeAdapter([redacted]))
    with db.read() as s:
        p2 = s.scalars(select(StoredRecord).where(col(StoredRecord.source_ref) == "p2")).one()
        assert p2.redacted_fields == ["titular_rut", "email"]


def test_a_recorder_for_another_source_is_refused(session: Session) -> None:
    with pytest.raises(ValueError, match="other"):
        DbProvenance(info(slug="other"), ORDER).start_run(session, "fake-source", "1")


@pytest.fixture
def comuna(session: Session) -> Comuna:
    session.add(Region(code=4, name="Coquimbo", roman="IV"))
    session.flush()
    c = Comuna(cut="04105", region_code=4, name="Paihuano", name_key="paihuano")
    session.add(c)
    session.flush()
    return c


def test_an_alias_resolves_to_its_comuna(session: Session, comuna: Comuna) -> None:
    repo = ComunaAliasRepository(session)
    repo.upsert(ComunaAlias(alias_key="paiguano", comuna_cut=comuna.cut, note="SEA snapshot spelling"))
    assert repo.comuna_for("paihuano") == comuna  # its own name first
    assert repo.comuna_for("paiguano") == comuna
    assert repo.comuna_for("atlantis") is None


@pytest.mark.parametrize("key", ["Paiguano", "paiguaño", " paiguano", "pai  guano", "pai-guano"])
def test_an_alias_key_must_be_normalised(session: Session, comuna: Comuna, key: str) -> None:
    session.add(ComunaAlias(alias_key=key, comuna_cut=comuna.cut))
    with pytest.raises(IntegrityError):
        session.flush()


def test_an_alias_points_at_a_real_comuna(session: Session) -> None:
    session.add(ComunaAlias(alias_key="nowhere", comuna_cut="99999"))
    with pytest.raises(IntegrityError):
        session.flush()
