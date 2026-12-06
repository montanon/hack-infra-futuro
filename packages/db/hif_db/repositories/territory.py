"""Repositories for regions, comunas and holidays (design §5.2).

The point-in-comuna query waits for the spatial helpers (HIF-67, #50) to reach this stack, so the
point and its checks are written once.
"""

from typing import ClassVar

from sqlalchemy import select
from sqlmodel import col

from hif_db.models import Comuna, Holiday, Region
from hif_db.repository import BaseRepository


class RegionRepository(BaseRepository[Region]):
    model = Region
    natural_key: ClassVar[tuple[str, ...]] = ("code",)


class ComunaRepository(BaseRepository[Comuna]):
    model = Comuna
    natural_key: ClassVar[tuple[str, ...]] = ("cut",)

    def by_name_key(self, name_key: str) -> Comuna | None:
        """The comuna with this normalised name, matched across the whole country: the 345 INE names are
        unique nationally, while sources often label a comuna with the region it was in before a split."""
        return self.session.scalars(select(Comuna).where(col(Comuna.name_key) == name_key)).one_or_none()


class HolidayRepository(BaseRepository[Holiday]):
    """``(day, region_code)`` is unique with NULLS NOT DISTINCT: one national holiday per day."""

    model = Holiday
    natural_key: ClassVar[tuple[str, ...]] = ("day", "region_code")
