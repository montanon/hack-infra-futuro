"""Territory (design §5.2): regions, comunas and the holiday calendar the legal-day arithmetic needs.

Official codes are the keys (D.S. 1.115/2018 makes the CUT the only coding State bodies may use):
``region.code`` 1-16 and ``comuna.cut`` as five zero-padded digits (INE ships it as an integer).
Comunas the INE layer lacks (Antártica, 12202) are seeded without geometry so foreign keys never fail.
"""

from datetime import date
from typing import Any

from geoalchemy2 import Geometry, WKBElement
from pydantic import ConfigDict
from sqlalchemy import CHAR, CheckConstraint, Index, SmallInteger, UniqueConstraint
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.ext.mutable import MutableDict
from sqlmodel import Field

from hif_db.models._base import SRID, Timestamped, content_hash_field, fk_field, id_field, import_run_field, one_of


class Region(Timestamped, table=True):
    __tablename__ = "region"
    __table_args__ = (
        UniqueConstraint("roman"),
        CheckConstraint("code BETWEEN 1 AND 16", name="code_range"),
        Index(None, "geom", postgresql_using="gist"),
    )
    model_config = ConfigDict(arbitrary_types_allowed=True)  # type: ignore[assignment]  # geometry values are WKBElement

    code: int = Field(primary_key=True, sa_type=SmallInteger, sa_column_kwargs={"autoincrement": False})
    name: str
    roman: str = Field(max_length=4)
    geom: WKBElement | None = Field(default=None, sa_type=Geometry("MULTIPOLYGON", srid=SRID, spatial_index=False))
    content_sha256: str | None = content_hash_field()
    import_run_id: int | None = import_run_field()


class Provincia(Timestamped, table=True):
    """A province, as INE names it. Comunas group into provinces; sources sometimes list a province
    where a comuna belongs (the SEA lists "Malleco"), and adapters recognise it here rather than
    guessing a comuna."""

    __tablename__ = "provincia"
    __table_args__ = (Index(None, "name_key"),)

    code: int = Field(primary_key=True, sa_type=SmallInteger, sa_column_kwargs={"autoincrement": False})
    region_code: int = fk_field("region.code", sa_type=SmallInteger)
    name: str
    name_key: str = Field(description="Normalised as comuna.name_key.")
    content_sha256: str | None = content_hash_field()
    import_run_id: int | None = import_run_field()


class Comuna(Timestamped, table=True):
    __tablename__ = "comuna"
    __table_args__ = (
        UniqueConstraint("name_key"),  # the 345 INE names are unique nationally; adapters match on it
        CheckConstraint("cut ~ '^[0-9]{5}$'", name="cut_digits"),
        Index(None, "geom", postgresql_using="gist"),
    )
    model_config = ConfigDict(arbitrary_types_allowed=True)  # type: ignore[assignment]  # geometry values are WKBElement

    cut: str = Field(primary_key=True, sa_type=CHAR(5))
    region_code: int = fk_field("region.code", sa_type=SmallInteger)
    provincia_code: int | None = Field(default=None, sa_type=SmallInteger)
    name: str
    name_key: str = Field(description="Lower case, accents removed: what adapters match names on.")
    geom: WKBElement | None = Field(default=None, sa_type=Geometry("MULTIPOLYGON", srid=SRID, spatial_index=False))
    census: dict[str, Any] = Field(
        default_factory=dict,
        sa_type=MutableDict.as_mutable(JSONB),
        sa_column_kwargs={"server_default": "{}", "nullable": False},
    )
    content_sha256: str | None = content_hash_field()
    import_run_id: int | None = import_run_field()


class Holiday(Timestamped, table=True):
    """A non-working day; national when ``region_code`` is null. Input to días hábiles arithmetic."""

    __tablename__ = "holiday"
    __table_args__ = (
        UniqueConstraint("day", "region_code", postgresql_nulls_not_distinct=True),
        one_of("scope", ("national", "regional"), "scope"),
        CheckConstraint("(scope = 'national') = (region_code IS NULL)", name="scope_region"),
    )

    id: int = id_field()  # set by the database at flush; never read before
    day: date
    name: str
    scope: str = Field(max_length=10)
    region_code: int | None = fk_field("region.code", nullable=True, sa_type=SmallInteger)
    legal_source: str | None = None


class ComunaAlias(Timestamped, table=True):
    """Another name a source gives a comuna (``paiguano`` for Paihuano), as a ``name_key``-normalised key.

    Adapters look a name up in ``comuna.name_key`` first, then here. Keys are normalised by the same
    function as ``comuna.name_key`` (lower case, no accents, one space between words).
    """

    __tablename__ = "comuna_alias"
    __table_args__ = (
        CheckConstraint("alias_key ~ '^[a-z0-9]+( [a-z0-9]+)*$'", name="alias_key_normalised"),
        Index(None, "comuna_cut"),
    )

    alias_key: str = Field(primary_key=True)
    comuna_cut: str = fk_field("comuna.cut", sa_type=CHAR(5))
    note: str | None = None  # where the variant was seen
    content_sha256: str | None = content_hash_field()
    import_run_id: int | None = import_run_field()
