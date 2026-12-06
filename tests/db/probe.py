"""A throwaway table for testing the data layer without depending on any real model.

It lives on its own ``MetaData``, so Alembic (which compares the models' metadata) never sees it.
It carries the provenance columns every imported table has: source, source_ref, content_sha256.
"""

from datetime import UTC, datetime
from typing import Any, ClassVar

from geoalchemy2 import Geography, Geometry
from sqlalchemy import Column, DateTime, MetaData, UniqueConstraint
from sqlmodel import Field, SQLModel

from hif_db.repository import BaseRepository
from hif_db.spatial_repository import SpatialRepository


def _now() -> datetime:
    return datetime.now(UTC)


class ProbeBase(SQLModel):
    metadata = MetaData()


class Probe(ProbeBase, table=True):
    __tablename__ = "probe"
    __table_args__ = (UniqueConstraint("source", "source_ref", name="uq_probe_source_ref"),)

    id: int | None = Field(default=None, primary_key=True)
    source: str
    source_ref: str
    name: str
    content_sha256: str
    created_at: datetime = Field(default_factory=_now, sa_column=Column(DateTime(timezone=True), nullable=False))
    updated_at: datetime | None = Field(default=None, sa_column=Column(DateTime(timezone=True), nullable=True))
    location: Any = Field(default=None, sa_column=Column(Geometry("POINT", srid=4326), nullable=True))


class UnhashedProbe(ProbeBase, table=True):
    """No content_sha256: every upsert of an existing key updates it."""

    __tablename__ = "unhashed_probe"
    __table_args__ = (UniqueConstraint("source_ref", name="uq_unhashed_probe_source_ref"),)

    id: int | None = Field(default=None, primary_key=True)
    source_ref: str
    name: str


class ProbeRepository(BaseRepository[Probe]):
    model = Probe
    natural_key: ClassVar[tuple[str, ...]] = ("source", "source_ref")


class UnhashedProbeRepository(BaseRepository[UnhashedProbe]):
    model = UnhashedProbe
    natural_key: ClassVar[tuple[str, ...]] = ("source_ref",)


class NaturalPkProbe(ProbeBase, table=True):
    """The natural key is the primary key itself, as for comuna.cut: no surrogate id."""

    __tablename__ = "natural_pk_probe"

    code: str = Field(primary_key=True, max_length=5)
    name: str


class NaturalPkProbeRepository(BaseRepository[NaturalPkProbe]):
    model = NaturalPkProbe
    natural_key: ClassVar[tuple[str, ...]] = ("code",)


class GeoProbe(ProbeBase, table=True):
    """A geography point with a plain GiST index, the shape of expediente.location."""

    __tablename__ = "geo_probe"

    id: int | None = Field(default=None, primary_key=True)
    name: str
    quality: str = "surveyed"
    location: Any = Field(default=None, sa_column=Column(Geography("POINT", srid=4326), nullable=False))


class GeoProbeRepository(SpatialRepository[GeoProbe]):
    model = GeoProbe
    geo_column: ClassVar[str] = "location"
