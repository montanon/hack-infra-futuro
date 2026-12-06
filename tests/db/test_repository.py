"""BaseRepository on real PostGIS, through subclasses for the probe tables."""

from datetime import UTC, datetime

import pytest
from geoalchemy2.elements import WKTElement
from sqlalchemy import event, func, select
from sqlalchemy.orm import Session
from sqlmodel import col

from hif_db import repository
from hif_db.repository import BaseRepository, UpsertResult
from tests.db.probe import (
    NaturalPkProbe,
    NaturalPkProbeRepository,
    Probe,
    ProbeBase,
    ProbeRepository,
    UnhashedProbe,
    UnhashedProbeRepository,
)


@pytest.fixture
def repo(session: Session) -> ProbeRepository:
    # DDL is transactional in Postgres: the tables disappear with the test's rollback.
    ProbeBase.metadata.create_all(session.connection())
    return ProbeRepository(session)


def _probe(ref: str, name: str = "x", sha: str | None = None, point: str | None = None) -> Probe:
    location = WKTElement(point, srid=4326) if point else None
    return Probe(source="t", source_ref=ref, name=name, content_sha256=sha or f"sha-{name}", location=location)


def test_add_assigns_an_id_and_get_finds_it(repo: ProbeRepository) -> None:
    added = repo.add(_probe("1", "first"))

    assert added.id is not None
    found = repo.get(added.id)
    assert found is not None
    assert found.name == "first"


def test_get_missing_returns_none(repo: ProbeRepository) -> None:
    assert repo.get(999_999) is None


def test_get_many_returns_found_ones_in_id_order_and_skips_missing(repo: ProbeRepository) -> None:
    a = repo.add(_probe("a"))
    b = repo.add(_probe("b"))
    assert a.id is not None
    assert b.id is not None

    found = repo.get_many([b.id, 999_999, a.id])

    assert [p.id for p in found] == [a.id, b.id]


def test_get_many_with_no_ids_is_empty(repo: ProbeRepository) -> None:
    assert repo.get_many([]) == []


def test_page_pages_by_id(repo: ProbeRepository) -> None:
    ids = [repo.add(_probe(str(i))).id for i in range(5)]

    assert [p.id for p in repo.page(limit=2)] == ids[:2]
    assert [p.id for p in repo.page(limit=2, offset=2)] == ids[2:4]
    assert [p.id for p in repo.page(limit=10, offset=4)] == ids[4:]
    assert repo.page(limit=10, offset=5) == []


def test_page_rejects_a_bad_limit(repo: ProbeRepository) -> None:
    with pytest.raises(ValueError, match="limit"):
        repo.page(limit=0)


def test_page_rejects_a_bad_offset(repo: ProbeRepository) -> None:
    with pytest.raises(ValueError, match="offset"):
        repo.page(limit=1, offset=-1)


def test_get_by_key_uses_the_natural_key(repo: ProbeRepository) -> None:
    repo.add(_probe("k", "keyed"))

    found = repo.get_by_key(source="t", source_ref="k")

    assert found is not None
    assert found.name == "keyed"
    assert repo.get_by_key(source="t", source_ref="absent") is None


def test_get_by_key_needs_exactly_the_natural_key(repo: ProbeRepository) -> None:
    with pytest.raises(ValueError, match="natural key"):
        repo.get_by_key(source="t")


def test_upsert_inserts_then_updates_in_place(repo: ProbeRepository, session: Session) -> None:
    first_id = repo.upsert(_probe("u", "old", point="POINT(-70.6 -33.4)")).id
    second = repo.upsert(_probe("u", "new", point="POINT(-71.0 -33.0)"))

    assert second.id == first_id
    stored = session.execute(select(col(Probe.id), col(Probe.name), func.ST_AsText(Probe.location))).all()
    assert [tuple(row) for row in stored] == [(first_id, "new", "POINT(-71 -33)")]


def test_upsert_of_unchanged_content_returns_the_stored_row(repo: ProbeRepository, session: Session) -> None:
    first_id = repo.upsert(_probe("u", "same")).id
    session.expunge_all()  # so the second call must load the row, not hand back the cached object

    again = repo.upsert(_probe("u", "same"))

    assert again.id == first_id
    assert again.name == "same"


def test_upsert_many_reports_inserted_updated_unchanged(repo: ProbeRepository) -> None:
    first = repo.upsert_many([_probe("1", "a"), _probe("2", "b")])
    again = repo.upsert_many([_probe("1", "a2"), _probe("2", "b"), _probe("3", "c")])

    assert first == UpsertResult(inserted=2, updated=0, unchanged=0)
    assert again == UpsertResult(inserted=1, updated=1, unchanged=1)
    assert sorted(p.name for p in repo.page(limit=10)) == ["a2", "b", "c"]


def test_rerunning_an_unchanged_import_is_a_no_op(repo: ProbeRepository) -> None:
    batch = [_probe("1", "a"), _probe("2", "b")]
    repo.upsert_many(batch)

    assert repo.upsert_many([_probe("1", "a"), _probe("2", "b")]) == UpsertResult(inserted=0, updated=0, unchanged=2)


def test_upsert_never_overwrites_insert_only_columns(repo: ProbeRepository, session: Session) -> None:
    created_at = repo.upsert(_probe("u", "old")).created_at  # a value, not the identity-mapped object
    later = _probe("u", "new")
    later.created_at = datetime(2030, 1, 1, tzinfo=UTC)

    repo.upsert(later)

    stored = session.execute(select(col(Probe.name), col(Probe.created_at))).one()
    assert stored.name == "new"
    assert stored.created_at == created_at


def test_upsert_stamps_updated_at_only_when_the_content_changed(repo: ProbeRepository) -> None:
    assert repo.upsert(_probe("u", "old")).updated_at is None

    assert repo.upsert(_probe("u", "old")).updated_at is None  # unchanged: no churn
    assert repo.upsert(_probe("u", "new")).updated_at is not None


def test_upsert_many_refuses_a_batch_that_repeats_a_key(repo: ProbeRepository) -> None:
    with pytest.raises(ValueError, match="twice"):
        repo.upsert_many([_probe("1", "a"), _probe("1", "b")])


def test_upsert_many_splits_large_batches(repo: ProbeRepository, monkeypatch: pytest.MonkeyPatch) -> None:
    # 9 columns per row, so 20 parameters allow 2 rows per statement: 5 rows take 3 statements.
    monkeypatch.setattr(repository, "MAX_BIND_PARAMS", 20)
    statements: list[object] = []
    event.listen(repo.session, "do_orm_execute", statements.append)

    result = repo.upsert_many([_probe(str(i), f"n{i}") for i in range(5)])

    assert result == UpsertResult(inserted=5, updated=0, unchanged=0)
    assert len(statements) == 3
    assert len(repo.page(limit=10)) == 5


def test_upsert_many_with_nothing_is_a_no_op(repo: ProbeRepository) -> None:
    assert repo.upsert_many([]) == UpsertResult(inserted=0, updated=0, unchanged=0)


def test_upsert_without_a_content_hash_compares_the_columns(session: Session) -> None:
    ProbeBase.metadata.create_all(session.connection())
    unhashed = UnhashedProbeRepository(session)
    unhashed.upsert_many([UnhashedProbe(source_ref="1", name="a")])

    same = unhashed.upsert_many([UnhashedProbe(source_ref="1", name="a")])
    changed = unhashed.upsert_many([UnhashedProbe(source_ref="1", name="b")])

    assert same == UpsertResult(inserted=0, updated=0, unchanged=1)
    assert changed == UpsertResult(inserted=0, updated=1, unchanged=0)


def test_upsert_without_a_natural_key_is_refused(session: Session) -> None:
    class Keyless(BaseRepository[Probe]):
        model = Probe

    with pytest.raises(TypeError, match="natural_key"):
        Keyless(session).upsert(_probe("1"))


def test_upsert_works_when_the_natural_key_is_the_primary_key(session: Session) -> None:
    ProbeBase.metadata.create_all(session.connection())
    comunas = NaturalPkProbeRepository(session)

    first = comunas.upsert_many([NaturalPkProbe(code="13101", name="Santiago")])
    again = comunas.upsert_many([NaturalPkProbe(code="13101", name="Santiago Centro")])

    assert first == UpsertResult(inserted=1, updated=0, unchanged=0)
    assert again == UpsertResult(inserted=0, updated=1, unchanged=0)
    found = comunas.get("13101")
    assert found is not None
    assert found.name == "Santiago Centro"
    assert [c.code for c in comunas.get_many(["13101", "99999"])] == ["13101"]
