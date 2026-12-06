"""Project folds stay one hop (HIF-100): ProjectWriter.fold builds them, the database refuses a chain."""

from datetime import date

import pytest
from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from sqlmodel import col

from hif_db.models import Expediente, Project
from hif_db.project_writer import ProjectWriter


def project(session: Session, key: str, filed_on: date | None = None, seia_id: int | None = None) -> int:
    p = Project(key=key, name=key)
    session.add(p)
    session.flush()
    if filed_on is not None and seia_id is not None:
        session.add(Expediente(project_id=p.id, seia_id=seia_id, name=key, filed_on=filed_on))
        session.flush()
    return p.id


def merged_into(session: Session, pid: int) -> int | None:
    return session.scalar(select(col(Project.merged_into_id)).where(col(Project.id) == pid))


def check_now(session: Session) -> None:
    """The one-hop FK is deferred to commit; the test transaction never commits, so check it now."""
    # SET CONSTRAINTS has no expression-API form; it is a statement about this transaction, not data.
    session.connection().exec_driver_sql("SET CONSTRAINTS ALL IMMEDIATE")


def test_folding_into_a_folded_project_lands_on_its_root(session: Session) -> None:
    a, b, c = (project(session, f"seia:{n}") for n in (1, 2, 3))
    writer = ProjectWriter(session)
    writer.fold(b, a, "modification_of")
    root = writer.fold(c, b, "refiling_of")  # b is folded into a: c lands on a
    assert root.id == a
    assert (merged_into(session, b), merged_into(session, c)) == (a, a)
    check_now(session)


def test_folding_a_project_with_members_moves_them(session: Session) -> None:
    a, b, c = (project(session, f"seia:{n}") for n in (1, 2, 3))
    writer = ProjectWriter(session)
    writer.fold(c, b, "modification_of")  # b now has a member
    writer.fold(b, a, "curated")
    assert (merged_into(session, b), merged_into(session, c)) == (a, a)
    basis = session.scalar(select(col(Project.merge_basis)).where(col(Project.id) == c))
    assert basis == "modification_of"  # a moved member keeps why it was folded
    check_now(session)


def test_folding_projects_already_one_is_a_no_op(session: Session) -> None:
    a, b = project(session, "seia:1"), project(session, "seia:2")
    writer = ProjectWriter(session)
    writer.fold(b, a, "curated")
    assert writer.fold(a, b, "curated").id == a
    assert (merged_into(session, a), merged_into(session, b)) == (None, a)


def test_the_database_refuses_a_chain(session: Session) -> None:
    a, b, c = (project(session, f"seia:{n}") for n in (1, 2, 3))
    session.execute(update(Project).where(col(Project.id) == b).values(merged_into_id=a, merge_basis="curated"))
    session.execute(update(Project).where(col(Project.id) == c).values(merged_into_id=b, merge_basis="curated"))
    with pytest.raises(IntegrityError, match="fk_project_merged_into_a_root"):
        check_now(session)


def test_the_database_refuses_folding_a_project_that_keeps_members(session: Session) -> None:
    a, b, c = (project(session, f"seia:{n}") for n in (1, 2, 3))
    session.execute(update(Project).where(col(Project.id) == c).values(merged_into_id=b, merge_basis="curated"))
    session.execute(update(Project).where(col(Project.id) == b).values(merged_into_id=a, merge_basis="curated"))
    with pytest.raises(IntegrityError, match="fk_project_merged_into_a_root"):
        check_now(session)


def test_a_fold_is_refused_for_itself_a_missing_project_or_a_bad_basis(session: Session) -> None:
    a = project(session, "seia:1")
    writer = ProjectWriter(session)
    with pytest.raises(ValueError, match="itself"):
        writer.fold(a, a, "curated")
    with pytest.raises(ValueError, match="basis"):
        writer.fold(a, a + 1, "whim")
    with pytest.raises(LookupError):
        writer.fold(a, a + 10_000, "curated")


def test_the_survivor_is_the_earliest_filed_then_the_lowest_key(session: Session) -> None:
    older = project(session, "seia:20", date(2015, 1, 1), 20)
    newer = project(session, "seia:10", date(2020, 1, 1), 10)
    undated_b, undated_a = project(session, "draft:b"), project(session, "draft:a")
    writer = ProjectWriter(session)
    assert writer.survivor(newer, older) == older
    assert writer.survivor(undated_a, newer) == newer  # no filing date sorts last
    assert writer.survivor(undated_b, undated_a) == undated_a  # then the lower key
    with pytest.raises(LookupError):
        writer.survivor(older, older + 10_000)


def test_generated_flags_follow_the_fold(session: Session) -> None:
    a, b = project(session, "seia:1"), project(session, "seia:2")
    ProjectWriter(session).fold(b, a, "curated")
    rows = session.execute(select(col(Project.id), col(Project.is_root)).where(col(Project.id).in_([a, b])))
    flags = dict(rows.all())
    assert flags == {a: True, b: False}


def test_folding_a_member_folds_its_whole_group(session: Session) -> None:
    a, b, c, d = (project(session, f"seia:{n}") for n in (1, 2, 3, 4))
    writer = ProjectWriter(session)
    writer.fold(c, b, "modification_of")
    writer.fold(d, b, "refiling_of")
    root = writer.fold(c, a, "curated")  # c is in b's group: the group moves
    assert root.id == a
    assert {merged_into(session, p) for p in (b, c, d)} == {a}
    bases = dict(
        session.execute(select(col(Project.id), col(Project.merge_basis)).where(col(Project.id).in_([b, c, d]))).all()
    )
    assert bases == {b: "curated", c: "modification_of", d: "refiling_of"}
    check_now(session)


def test_the_writer_reads_the_locked_row_not_a_stale_copy(session: Session) -> None:
    a, b, c = (project(session, f"seia:{n}") for n in (1, 2, 3))
    stale = session.get(Project, b)
    assert stale is not None
    assert stale.merged_into_id is None  # loaded before b is folded behind the ORM's back
    session.execute(update(Project).where(col(Project.id) == b).values(merged_into_id=a, merge_basis="curated"))
    ProjectWriter(session).fold(c, b, "curated")  # b's root is a, read under the lock
    assert merged_into(session, c) == a
    check_now(session)
