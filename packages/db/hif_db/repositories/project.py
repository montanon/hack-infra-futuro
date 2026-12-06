"""Repositories for projects and expedientes (design §5.4), with the list queries the apps need."""

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date
from typing import Any, ClassVar

from sqlalchemy import ColumnElement, exists, select
from sqlmodel import col

from hif_db.models import Comuna, Expediente, ExpedienteComuna, ExpedienteLink, Project, Typology
from hif_db.models.project import INSTRUMENTS, LISTING_STATUSES
from hif_db.repository import BaseRepository
from hif_db.spatial_repository import SpatialRepository

MAX_PAGE = 500
# The seed's rule: placeholder points are not locations, so distance queries never use them.
SURVEYED = col(Expediente.location_quality) == "surveyed"


class ProjectRepository(BaseRepository[Project]):
    """A project's fold (``merged_into_id``, ``merge_basis``) is a curation decision, never an import's:
    both are insert-only, so re-running a source never undoes a merge."""

    model = Project
    natural_key: ClassVar[tuple[str, ...]] = ("key",)
    insert_only: ClassVar[frozenset[str]] = frozenset({"id", "created_at", "merged_into_id", "merge_basis"})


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

    def conditions(self) -> list[ColumnElement[bool]]:
        """The filter as WHERE conditions, after checking it."""
        self.check()
        found: list[ColumnElement[bool]] = []
        if self.listing_statuses:
            found.append(col(Expediente.listing_status).in_(self.listing_statuses))
        if self.instrument is not None:
            found.append(col(Expediente.instrument) == self.instrument)
        if self.filed_from is not None:
            found.append(col(Expediente.filed_on) >= self.filed_from)
        if self.filed_to is not None:
            found.append(col(Expediente.filed_on) <= self.filed_to)
        return found


class ExpedienteRepository(SpatialRepository[Expediente]):
    """``project_id`` is insert-only: projects merge by pointing one at the other, so an expediente's
    project never changes, whatever a later import computes."""

    model = Expediente
    geo_column: ClassVar[str] = "location"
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

    def near(
        self,
        lon: float,
        lat: float,
        radius_m: float,
        *,
        where: ExpedienteFilter = ExpedienteFilter(),
        limit: int,
    ) -> list[tuple[Expediente, float]]:
        """Expedientes located within ``radius_m`` metres, nearest first, with their distance in metres.
        Only surveyed points count: a placeholder (a whole-degree point standing in for an unknown
        location) or a missing one is never near anything."""
        _check_page(limit, 0)
        return self.within_radius(lon, lat, radius_m, limit=limit, where=[*where.conditions(), SURVEYED])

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
        _check_page(limit, offset)
        stmt = select(Expediente).where(inside, *where.conditions())
        stmt = stmt.order_by(col(Expediente.filed_on).desc().nulls_last(), col(Expediente.id))
        stmt = stmt.limit(limit).offset(offset)
        return list(self.session.scalars(stmt))


def _check_page(limit: int, offset: int) -> None:
    if not 1 <= limit <= MAX_PAGE:
        raise ValueError(f"limit must be within 1..{MAX_PAGE}, got {limit}")
    if offset < 0:
        raise ValueError(f"offset must not be negative, got {offset}")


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
