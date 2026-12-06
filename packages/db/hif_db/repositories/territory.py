"""Repositories for regions, comunas and holidays (design §5.2)."""

from typing import ClassVar

from sqlalchemy import func, select
from sqlmodel import col

from hif_db import spatial
from hif_db.models import Comuna, ComunaAlias, Holiday, Provincia, Region
from hif_db.repository import BaseRepository


class RegionRepository(BaseRepository[Region]):
    model = Region
    natural_key: ClassVar[tuple[str, ...]] = ("code",)


class ProvinciaRepository(BaseRepository[Provincia]):
    model = Provincia
    natural_key: ClassVar[tuple[str, ...]] = ("code",)


class ComunaRepository(BaseRepository[Comuna]):
    model = Comuna
    natural_key: ClassVar[tuple[str, ...]] = ("cut",)

    def containing(self, lon: float, lat: float) -> Comuna | None:
        """The comuna whose outline covers the point (its border included), or None outside every comuna.
        Two comunas share a border: a point on it gets the lower code, so the answer is stable."""
        spatial.check_point(lon, lat)
        covers = func.ST_Covers(col(Comuna.geom), spatial.planar_point(lon, lat))
        return self.session.scalars(select(Comuna).where(covers).order_by(col(Comuna.cut)).limit(1)).first()

    def by_name_key(self, name_key: str) -> Comuna | None:
        """The comuna with this normalised name, matched across the whole country: the 345 INE names are
        unique nationally, while sources often label a comuna with the region it was in before a split."""
        return self.session.scalars(select(Comuna).where(col(Comuna.name_key) == name_key)).one_or_none()


class HolidayRepository(BaseRepository[Holiday]):
    """``(day, region_code)`` is unique with NULLS NOT DISTINCT: one national holiday per day."""

    model = Holiday
    natural_key: ClassVar[tuple[str, ...]] = ("day", "region_code")


class ComunaAliasRepository(BaseRepository[ComunaAlias]):
    model = ComunaAlias
    natural_key: ClassVar[tuple[str, ...]] = ("alias_key",)

    def comuna_for(self, name_key: str) -> Comuna | None:
        """The comuna a normalised name means: its own ``name_key`` first, then an alias."""
        own = ComunaRepository(self.session).by_name_key(name_key)
        if own is not None:
            return own
        alias = self.session.get(ComunaAlias, name_key)
        return None if alias is None else self.session.get(Comuna, alias.comuna_cut)
