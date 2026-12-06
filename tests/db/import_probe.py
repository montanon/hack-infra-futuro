"""Probe tables, a fake adapter and a fake provenance recorder for testing the import runner.

A parent and a child: the child's foreign key is filled by the adapter's resolve hook from the
parent's natural key, the way an expediente's comunas point at the expediente.
"""

import hashlib
from collections.abc import Iterable, Sequence
from dataclasses import dataclass, field
from typing import Any, ClassVar

from sqlalchemy import UniqueConstraint, select
from sqlalchemy.orm import Session, registry
from sqlmodel import Field, SQLModel, col

from hif_db.importing import Derived, ImportReport, SourceRecord
from hif_db.repository import BaseRepository
from tests.db.probe import ProbeBase, UnhashedProbe


def sha(*parts: object) -> str:
    return hashlib.sha256(repr(parts).encode()).hexdigest()


class Parent(ProbeBase, table=True):
    __tablename__ = "import_parent"
    __table_args__ = (UniqueConstraint("ref", name="uq_import_parent_ref"),)

    id: int = Field(default=None, primary_key=True)  # set by the database at flush
    ref: str
    name: str
    content_sha256: str


class Child(ProbeBase, table=True):
    __tablename__ = "import_child"
    __table_args__ = (UniqueConstraint("parent_ref", "label", name="uq_import_child_parent_ref_label"),)

    id: int = Field(default=None, primary_key=True)  # set by the database at flush
    parent_id: int = Field(foreign_key="import_parent.id")
    parent_ref: str  # the natural-key reference the resolve hook reads
    label: str
    content_sha256: str


class ParentRepository(BaseRepository[Parent]):
    model = Parent
    natural_key: ClassVar[tuple[str, ...]] = ("ref",)


class ChildRepository(BaseRepository[Child]):
    model = Child
    natural_key: ClassVar[tuple[str, ...]] = ("parent_ref", "label")


def parent(ref: str, name: str) -> Parent:
    return Parent(ref=ref, name=name, content_sha256=sha(ref, name))


def child(parent_ref: str, label: str) -> Child:
    return Child(parent_id=0, parent_ref=parent_ref, label=label, content_sha256=sha(parent_ref, label))


@dataclass
class FakeAdapter:
    """Yields the records it was given; resolves children to their parents by natural key."""

    records_: list[SourceRecord]
    data_source_slug: str = "fake-source"
    version: str = "1"
    resolved: list[tuple[str, int]] = field(default_factory=list)

    def records(self) -> Iterable[SourceRecord]:
        yield from self.records_

    def resolve(self, table: type[SQLModel], rows: list[SQLModel], session: Session) -> list[SQLModel]:
        self.resolved.append((table.__name__, len(rows)))
        if table is not Child:
            return rows
        children = [r for r in rows if isinstance(r, Child)]
        refs = {c.parent_ref for c in children}
        found = session.execute(select(col(Parent.ref), col(Parent.id)).where(col(Parent.ref).in_(refs)))
        ids = dict(found.all())
        kept: list[SQLModel] = []
        for c in children:
            if c.parent_ref in ids:  # a child of an unknown parent is dropped: counted as rejected
                c.parent_id = ids[c.parent_ref]
                kept.append(c)
        return kept


@dataclass
class FakeRecorder:
    """Records what the runner tells provenance, and writes it to the unhashed probe table, so a test
    can see which of those writes were committed (each in its own transaction, or with its batch)."""

    calls: list[tuple[str, Any]] = field(default_factory=list)
    derived: list[tuple[str, SQLModel]] = field(default_factory=list)
    fail_on_finish: bool = False

    def start_run(self, session: Session, slug: str, version: str) -> int:
        self.calls.append(("start", (slug, version)))
        session.add(UnhashedProbe(source_ref="run", name="started"))
        return 7

    def record(
        self,
        session: Session,
        run_id: int,
        records: Sequence[SourceRecord],
        *,
        derived: Sequence[tuple[str, SQLModel]] = (),
    ) -> None:
        self.derived.extend(derived)
        refs = [r.source_ref for r in records]
        self.calls.append(("record", (run_id, refs)))
        session.add(UnhashedProbe(source_ref="batch:" + ",".join(refs), name="recorded"))

    def finish_run(self, session: Session, run_id: int, report: ImportReport, error: BaseException | None) -> None:
        self.calls.append(("finish", (run_id, report.totals(), error)))
        if self.fail_on_finish:
            raise RuntimeError("provenance is down")
        run = session.scalars(select(UnhashedProbe).where(col(UnhashedProbe.source_ref) == "run")).one()
        run.name = "failed" if error else "ok"


@dataclass
class ExplodingAdapter(FakeAdapter):
    """Raises while iterating, after ``good`` records: a file that turns out to be truncated."""

    good: int = 0

    def records(self) -> Iterable[SourceRecord]:
        yield from self.records_[: self.good]
        raise OSError("unexpected end of file")


def record(ref: str, *rows: SQLModel) -> SourceRecord:
    return SourceRecord(source_ref=ref, payload={"ref": ref}, rows=rows)


@dataclass
class DerivingAdapter:
    """Records carry only parents; each record's payload names its children, which ``derive`` builds
    once the parents are written, with the parent's real id. ``fail_deriving`` raises inside derive."""

    records_: list[SourceRecord]
    data_source_slug: str = "deriving-source"
    version: str = "1"
    fail_deriving: bool = False

    def records(self) -> Iterable[SourceRecord]:
        yield from self.records_

    def derive(self, table: type[SQLModel], records: Sequence[SourceRecord], session: Session) -> Derived:
        if table is not Child:
            return Derived(())
        if self.fail_deriving:
            raise RuntimeError("cannot read the children")
        wanted = {(r.payload["parent"], label) for r in records for label in r.payload["children"]}
        refs = {ref for ref, _ in wanted}
        found = session.execute(select(col(Parent.ref), col(Parent.id)).where(col(Parent.ref).in_(refs)))
        ids = dict(found.all())
        kept = [(ref, label) for ref, label in sorted(wanted) if ref in ids]
        rows = [
            Child(parent_id=ids[ref], parent_ref=ref, label=label, content_sha256=sha(ref, label))
            for ref, label in kept
        ]
        # Each child came from its parent's record, whose source_ref is the parent's ref.
        return Derived(rows, rejected=len(wanted) - len(rows), origins=[ref for ref, _ in kept])


def family(ref: str, *children: str, with_parent: bool = True) -> SourceRecord:
    rows = [parent(ref, ref.upper())] if with_parent else []
    return SourceRecord(source_ref=ref, payload={"parent": ref, "children": list(children)}, rows=rows)


# Two tables that reference each other, on their own metadata so no test ever creates them.
class CycleBase(SQLModel, registry=registry()):
    pass


class Hen(CycleBase, table=True):
    __tablename__ = "cycle_hen"
    id: int = Field(primary_key=True)
    egg_id: int = Field(foreign_key="cycle_egg.id")


class Egg(CycleBase, table=True):
    __tablename__ = "cycle_egg"
    id: int = Field(primary_key=True)
    hen_id: int = Field(foreign_key="cycle_hen.id")


class HenRepository(BaseRepository[Hen]):
    model = Hen


class EggRepository(BaseRepository[Egg]):
    model = Egg
