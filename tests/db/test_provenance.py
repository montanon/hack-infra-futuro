"""The real provenance recorder, through the import runner on real PostGIS (HIF-86). Synthetic sources only."""

import io
from collections.abc import Iterator

import pytest
from sqlalchemy import delete, select
from sqlalchemy.engine import Engine
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from sqlmodel import SQLModel, col

from hif_db.importing import ImportRunError, SourceRecord, run_import
from hif_db.models import Comuna, ComunaAlias, DataSource, ImportRun, Region, SourceRecordEntity
from hif_db.models import SourceRecord as StoredRecord
from hif_db.provenance import DbProvenance, SourceInfo, payload_sha256
from hif_db.repositories import ComunaAliasRepository
from hif_db.service import DatabaseService
from tests.db.import_probe import ChildRepository, ExplodingAdapter, FakeAdapter, ParentRepository, child, parent
from tests.db.probe import ProbeBase

ORDER = (ParentRepository, ChildRepository)
INFO = SourceInfo(title="Fake source", kind="file", publisher="Nobody", licence="CC0-1.0")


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


def load(db: DatabaseService, adapter: FakeAdapter, info: SourceInfo = INFO) -> None:
    run_import(db, adapter, ORDER, batch_size=1, provenance=DbProvenance(info, ORDER), out=io.StringIO())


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
        assert stored["p1"].payload_sha256 == payload_sha256({"ref": "p1"})
        assert stored["p1"].first_run_id == stored["p1"].last_run_id == run.id
        links = s.execute(
            select(
                col(StoredRecord.source_ref), col(SourceRecordEntity.entity_type), col(SourceRecordEntity.entity_key)
            ).join(StoredRecord, col(StoredRecord.id) == col(SourceRecordEntity.source_record_id))
        )
        assert {tuple(row) for row in links} == {
            ("p1", "import_parent", "p1"),
            ("p1", "import_child", "p1|a"),
            ("p1", "import_child", "p1|b"),
            ("p2", "import_parent", "p2"),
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
    load(db, changed, SourceInfo(title="Fake source", kind="file", licence="CC-BY-4.0"))
    with db.read() as s:
        assert s.scalars(select(DataSource)).one().licence == "CC-BY-4.0"
        p1 = s.scalars(select(StoredRecord).where(col(StoredRecord.source_ref) == "p1")).one()
        assert p1.payload == {"ref": "p1", "note": "revised"}
        assert p1.payload_sha256 == payload_sha256({"note": "revised", "ref": "p1"})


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
        DbProvenance(INFO, ORDER).record(session, 1, [])


def test_payload_hash_ignores_key_order() -> None:
    assert payload_sha256({"a": 1, "b": "ñ"}) == payload_sha256({"b": "ñ", "a": 1})
    assert payload_sha256({"a": 1}) != payload_sha256({"a": 2})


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
