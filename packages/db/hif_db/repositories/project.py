"""Repositories for projects and expedientes (design §5.4), with the list queries the apps need.

"Expedientes near a point" waits for the spatial helpers (HIF-67, #50) to reach this stack.
"""

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date
from typing import Any, ClassVar

from sqlalchemy import Select, exists, select
from sqlmodel import col

from hif_db.models import Comuna, Expediente, ExpedienteComuna, ExpedienteLink, Project, Typology
from hif_db.models.project import INSTRUMENTS, LISTING_STATUSES
from hif_db.repository import BaseRepository

MAX_PAGE = 500


class ProjectRepository(BaseRepository[Project]):
    model = Project
    natural_key: ClassVar[tuple[str, ...]] = ("key",)


@dataclass(frozen=True)
class ExpedienteFilter:
    """Optional filters for expediente lists; an empty filter matches everything."""

    listing_statuses: Sequence[str] = ()
    instrument: str | None = None
    filed_from: date | None = None
    filed_to: date | None = None

    def check(self) -> None:
        unknown = set(self.listing_statuses) - set(LISTING_STATUSES)
        if unknown:
            raise ValueError(f"unknown listing status {sorted(unknown)}; e-SEIA's are {list(LISTING_STATUSES)}")
        if self.instrument is not None and self.instrument not in INSTRUMENTS:
            raise ValueError(f"instrument must be one of {list(INSTRUMENTS)}, got {self.instrument!r}")
        if self.filed_from and self.filed_to and self.filed_from > self.filed_to:
            raise ValueError(f"filed_from ({self.filed_from}) is after filed_to ({self.filed_to})")

    def apply(self, stmt: Select[Any]) -> Select[Any]:
        if self.listing_statuses:
            stmt = stmt.where(col(Expediente.listing_status).in_(self.listing_statuses))
        if self.instrument is not None:
            stmt = stmt.where(col(Expediente.instrument) == self.instrument)
        if self.filed_from is not None:
            stmt = stmt.where(col(Expediente.filed_on) >= self.filed_from)
        if self.filed_to is not None:
            stmt = stmt.where(col(Expediente.filed_on) <= self.filed_to)
        return stmt


class ExpedienteRepository(BaseRepository[Expediente]):
    """``project_id`` is insert-only: a merge re-points an expediente, and a re-import must not undo it."""

    model = Expediente
    natural_key: ClassVar[tuple[str, ...]] = ("seia_id",)
    insert_only: ClassVar[frozenset[str]] = frozenset({"id", "created_at", "project_id"})

    def by_seia_id(self, seia_id: int) -> Expediente | None:
        return self.get_by_key(seia_id=seia_id)

    def in_comuna(
        self, cut: str, *, where: ExpedienteFilter = ExpedienteFilter(), limit: int, offset: int = 0
    ) -> list[Expediente]:
        """Expedientes that lie in the comuna (listed by the source or found from their point), newest
        filing first."""
        inside = exists().where(
            col(ExpedienteComuna.expediente_id) == col(Expediente.id), col(ExpedienteComuna.comuna_cut) == cut
        )
        return self._list(inside, where, limit, offset)

    def in_region(
        self, code: int, *, where: ExpedienteFilter = ExpedienteFilter(), limit: int, offset: int = 0
    ) -> list[Expediente]:
        """Expedientes that lie in any comuna of the region, newest filing first."""
        inside = exists().where(
            col(ExpedienteComuna.expediente_id) == col(Expediente.id),
            col(ExpedienteComuna.comuna_cut) == col(Comuna.cut),
            col(Comuna.region_code) == code,
        )
        return self._list(inside, where, limit, offset)

    def _list(self, inside: Any, where: ExpedienteFilter, limit: int, offset: int) -> list[Expediente]:
        if not 1 <= limit <= MAX_PAGE:
            raise ValueError(f"limit must be within 1..{MAX_PAGE}, got {limit}")
        if offset < 0:
            raise ValueError(f"offset must not be negative, got {offset}")
        where.check()
        stmt = where.apply(select(Expediente).where(inside))
        stmt = stmt.order_by(col(Expediente.filed_on).desc().nulls_last(), col(Expediente.id))
        stmt = stmt.limit(limit).offset(offset)
        return list(self.session.scalars(stmt))


class ExpedienteComunaRepository(BaseRepository[ExpedienteComuna]):
    """Every column is key: a re-run that finds the link counts it as unchanged."""

    model = ExpedienteComuna
    natural_key: ClassVar[tuple[str, ...]] = ("expediente_id", "comuna_cut", "basis")


class ExpedienteLinkRepository(BaseRepository[ExpedienteLink]):
    model = ExpedienteLink
    natural_key: ClassVar[tuple[str, ...]] = ("from_expediente_id", "to_expediente_id", "kind")


class TypologyRepository(BaseRepository[Typology]):
    model = Typology
    natural_key: ClassVar[tuple[str, ...]] = ("code", "regulation")
