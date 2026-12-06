"""The one writer of project folds (design §5.4, HIF-100).

Two projects turn out to be one undertaking (a modification, a re-filing, a filed draft, a curator's
call): the absorbed one is folded into the survivor. Folds stay one hop, so a reader's
``coalesce(merged_into_id, id)`` is always the root. The database refuses a chain at commit (the deferred
``fk_project_merged_into_a_root``); this writer builds the fold so it never makes one.
"""

from collections.abc import Iterable

from sqlalchemy import func, select, update
from sqlalchemy.orm import Session
from sqlmodel import col

from hif_db.models import Expediente, Project
from hif_db.models.project import MERGE_BASES


class ProjectWriter:
    def __init__(self, session: Session) -> None:
        self.session = session

    def fold(self, absorbed_id: int, survivor_id: int, basis: str) -> Project:
        """Fold ``absorbed``'s group into ``survivor``'s root, and return the root.

        Both projects resolve to their roots first. Folding into a folded project lands on what absorbed it.
        Folding a member folds its whole group; the group's root takes ``basis``, and its members keep their
        own. Every row involved is locked in one id-ordered statement, so two folds cannot deadlock. Roots
        are re-read under the lock; if a concurrent fold moved one, the lock widens and the read repeats.
        """
        if basis not in MERGE_BASES:
            raise ValueError(f"basis must be one of {list(MERGE_BASES)}, got {basis!r}")
        if absorbed_id == survivor_id:
            raise ValueError(f"project {absorbed_id} cannot be folded into itself")
        wanted = {absorbed_id, survivor_id}
        while True:
            rows = self._lock(wanted)
            absorbed_root = rows[absorbed_id].merged_into_id or absorbed_id
            survivor_root = rows[survivor_id].merged_into_id or survivor_id
            if {absorbed_root, survivor_root} <= wanted:
                break
            wanted |= {absorbed_root, survivor_root}  # rare: lock the roots too, in id order, and re-read
        if absorbed_root == survivor_root:
            return rows[survivor_root]  # already one project
        members = col(Project.merged_into_id) == absorbed_root
        self.session.execute(update(Project).where(members).values(merged_into_id=survivor_root, updated_at=func.now()))
        self.session.execute(
            update(Project)
            .where(col(Project.id) == absorbed_root)
            .values(merged_into_id=survivor_root, merge_basis=basis, updated_at=func.now())
        )
        self.session.expire_all()
        return rows[survivor_root]

    def survivor(self, a_id: int, b_id: int) -> int:
        """Which of two projects survives a fold: the one whose earliest expediente was filed first (a
        project with no filing date last), then the lower ``key``. Any rebuild order picks the same one."""
        first_filed = (
            select(func.min(Expediente.filed_on)).where(col(Expediente.project_id) == Project.id).scalar_subquery()
        )
        ranked = self.session.execute(
            select(col(Project.id))
            .where(col(Project.id).in_([a_id, b_id]))
            .order_by(first_filed.asc().nulls_last(), col(Project.key))
        )
        ids = list(ranked.scalars())
        if len(ids) != len({a_id, b_id}):
            raise LookupError(f"project {a_id} or {b_id} does not exist")
        return ids[0]

    def _lock(self, ids: Iterable[int]) -> dict[int, Project]:
        wanted = sorted(set(ids))
        rows = self.session.scalars(
            select(Project)
            .where(col(Project.id).in_(wanted))
            .order_by(col(Project.id))
            .with_for_update()
            .execution_options(populate_existing=True)  # the locked row, never a stale identity-map copy
        ).all()
        found = {p.id: p for p in rows}
        missing = set(wanted) - set(found)
        if missing:
            raise LookupError(f"no project {sorted(missing)}")
        return found
