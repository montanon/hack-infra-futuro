"""Geodata (design §5.10, and §5.4 for ``project_part``): every spatial layer in three tables, not a table
per layer.

- ``geo_layer`` is one layer, loaded or only catalogued (``loaded = false`` with its ``query_url``: the
  SEA's ArcGIS catalogue lists 2,076 layers we can fetch on demand).
- ``geo_feature`` is one feature of a layer, any geometry type, with only whitelisted properties; the
  layer records which fields its importer dropped (``redacted_fields``).
- ``geo_feature_part`` is a feature cut by ``ST_Subdivide(geom, 256)`` and stored as geography, for
  "features of these layers near this point" (Q4): a 500,000-vertex polygon is slow to measure whole,
  and the composite GiST index on ``(geo_layer_id, geog)`` (btree_gist) serves the layer filter and the
  distance together. Parts are derived: ``GeoFeatureRepository`` rebuilds a feature's parts whenever it
  writes the feature with new content, so they never go stale.
- ``project_part`` is a project's own footprint (works, area of influence) as its source draws it.
"""

from datetime import datetime
from decimal import Decimal
from typing import Any

from geoalchemy2 import Geography, Geometry, WKBElement
from pydantic import ConfigDict
from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    DateTime,
    ForeignKeyConstraint,
    Index,
    Numeric,
    Text,
    UniqueConstraint,
    false,
)
from sqlalchemy.dialects.postgresql import ARRAY
from sqlmodel import Field

from hif_db.models._base import (
    SRID,
    Timestamped,
    content_hash_field,
    fk_field,
    hex_sha256,
    id_field,
    import_run_field,
    jsonb_field,
    one_of,
)

PART_KINDS = ("work", "area_of_influence")
# Vertices per subdivided part: small enough that each distance test is cheap.
PART_MAX_VERTICES = 256


def _text_array() -> Any:
    return Field(
        default_factory=list, sa_type=ARRAY(Text), sa_column_kwargs={"server_default": "{}", "nullable": False}
    )


class GeoLayer(Timestamped, table=True):
    __tablename__ = "geo_layer"
    __table_args__ = (
        UniqueConstraint("slug"),
        CheckConstraint("feature_count IS NULL OR feature_count >= 0", name="feature_count_not_negative"),
        # A layer we hold no copy of must say where to fetch it.
        CheckConstraint("loaded OR query_url IS NOT NULL", name="unloaded_has_query_url"),
    )

    id: int = id_field()  # set by the database at flush; never read before
    slug: str = Field(max_length=200, description="Manifest id (mma-snaspe) or sea-arcgis:<service>:<layer id>.")
    title: str
    theme: str | None = Field(default=None, max_length=60)
    art11_letters: list[str] = _text_array()  # Ley 19.300 art. 11 letters the layer bears on
    data_source_id: int = fk_field("data_source.id")
    geometry_type: str | None = Field(default=None, max_length=40, description="As the source declares it.")
    feature_count: int | None = Field(default=None, description="As the source reports it; unknown until counted.")
    retrieved_at: datetime | None = Field(default=None, sa_type=DateTime(timezone=True))
    licence: str | None = None
    redacted_fields: list[str] = _text_array()  # source fields the importer dropped (not whitelisted)
    query_url: str | None = None
    requires_token: bool = Field(default=False, sa_column_kwargs={"server_default": false()})
    loaded: bool = Field(default=False, sa_column_kwargs={"server_default": false()})
    content_sha256: str | None = content_hash_field()
    import_run_id: int | None = import_run_field()


class GeoFeature(Timestamped, table=True):
    __tablename__ = "geo_feature"
    __table_args__ = (
        UniqueConstraint("geo_layer_id", "source_ref"),  # also serves lookups by layer: no index of its own
        UniqueConstraint("id", "geo_layer_id"),  # the target of the parts' composite foreign key
        Index(None, "geom", postgresql_using="gist"),
        hex_sha256(),
    )
    model_config = ConfigDict(arbitrary_types_allowed=True)  # type: ignore[assignment]  # geometry values are WKBElement

    id: int = id_field()  # set by the database at flush; never read before
    geo_layer_id: int = Field(foreign_key="geo_layer.id", ondelete="RESTRICT", sa_type=BigInteger)
    source_ref: str = Field(description="The feature's id in its source (OBJECTID, a code).")
    name: str | None = None
    geom: WKBElement = Field(sa_type=Geometry("GEOMETRY", srid=SRID, spatial_index=False, nullable=False))
    properties: dict[str, Any] = jsonb_field()  # whitelisted fields only
    content_sha256: str | None = content_hash_field()
    import_run_id: int | None = import_run_field()


class GeoFeaturePart(Timestamped, table=True):
    __tablename__ = "geo_feature_part"
    __table_args__ = (
        # A part's layer is its feature's: the pair is one foreign key, so the copy cannot disagree.
        ForeignKeyConstraint(
            ["geo_feature_id", "geo_layer_id"],
            ["geo_feature.id", "geo_feature.geo_layer_id"],
            ondelete="CASCADE",
            onupdate="CASCADE",
        ),
        Index(None, "geo_feature_id"),
        Index(None, "geo_layer_id", "geog", postgresql_using="gist"),
    )
    model_config = ConfigDict(arbitrary_types_allowed=True)  # type: ignore[assignment]  # geography values are WKBElement

    id: int = id_field()  # set by the database at flush; never read before
    geo_feature_id: int = Field(sa_type=BigInteger)
    geo_layer_id: int = Field(sa_type=BigInteger)  # the feature's, copied for the composite index
    geog: WKBElement = Field(sa_type=Geography("GEOMETRY", srid=SRID, spatial_index=False, nullable=False))


class ProjectPart(Timestamped, table=True):
    __tablename__ = "project_part"
    __table_args__ = (
        UniqueConstraint("data_source_id", "source_ref"),
        Index(None, "geom", postgresql_using="gist"),
        one_of("kind", PART_KINDS, "kind"),
        CheckConstraint("area_ha IS NULL OR area_ha >= 0", name="area_not_negative"),
        hex_sha256(),
    )
    model_config = ConfigDict(arbitrary_types_allowed=True)  # type: ignore[assignment]  # geometry values are WKBElement

    id: int = id_field()  # set by the database at flush; never read before
    expediente_id: int = fk_field("expediente.id")
    data_source_id: int = fk_field("data_source.id")
    source_ref: str
    kind: str = Field(max_length=20)
    name: str | None = None
    phase: str | None = Field(default=None, max_length=40)
    geom: WKBElement = Field(sa_type=Geometry("GEOMETRY", srid=SRID, spatial_index=False, nullable=False))
    area_ha: Decimal | None = Field(default=None, sa_type=Numeric(14, 4))
    properties: dict[str, Any] = jsonb_field()
    content_sha256: str | None = content_hash_field()
    import_run_id: int | None = import_run_field()
