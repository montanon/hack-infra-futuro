"""Repositories for geodata layers, features and project footprints (design §5.10), and the "features of
these layers near a point" query (Q4) over the subdivided parts."""

from collections.abc import Sequence
from dataclasses import dataclass
from typing import ClassVar

from geoalchemy2 import Geography
from sqlalchemy import cast, delete, func, insert, select
from sqlmodel import col

from hif_db import spatial
from hif_db.models import GeoFeature, GeoFeaturePart, GeoLayer, ProjectPart
from hif_db.models._base import SRID
from hif_db.models.geodata import PART_MAX_VERTICES
from hif_db.repository import BaseRepository

MAX_PAGE = 500


@dataclass(frozen=True)
class NearbyFeature:
    feature: GeoFeature
    distance_m: float  # to the feature's nearest part: 0 when the point is inside it


class GeoLayerRepository(BaseRepository[GeoLayer]):
    model = GeoLayer
    natural_key: ClassVar[tuple[str, ...]] = ("slug",)


class GeoFeatureRepository(BaseRepository[GeoFeature]):
    """A feature's parts are derived from its geometry: after writing features, ``refresh_parts`` them."""

    model = GeoFeature
    natural_key: ClassVar[tuple[str, ...]] = ("geo_layer_id", "source_ref")

    def refresh_parts(self, feature_ids: Sequence[int]) -> int:
        """Rebuild the features' parts from their geometry (``ST_Subdivide``, as geography); how many
        parts they now have."""
        if not feature_ids:
            return 0
        self.session.execute(delete(GeoFeaturePart).where(col(GeoFeaturePart.geo_feature_id).in_(feature_ids)))
        pieces = cast(func.ST_Subdivide(col(GeoFeature.geom), PART_MAX_VERTICES), Geography(srid=SRID))
        parts = select(col(GeoFeature.id), col(GeoFeature.geo_layer_id), pieces).where(
            col(GeoFeature.id).in_(feature_ids)
        )
        written = self.session.execute(
            insert(GeoFeaturePart)
            .from_select(["geo_feature_id", "geo_layer_id", "geog"], parts)
            .returning(col(GeoFeaturePart.id))
        )
        return len(written.all())

    def near(
        self, layer_ids: Sequence[int], lon: float, lat: float, radius_m: float, *, limit: int
    ) -> list[NearbyFeature]:
        """Features of the layers within ``radius_m`` metres of the point, nearest first (ties by id), each
        once, at the distance of its nearest part. Served by the GiST index on ``(geo_layer_id, geog)``."""
        spatial.check_point(lon, lat)
        spatial.check_positive("radius_m", radius_m)
        if not 1 <= limit <= MAX_PAGE:
            raise ValueError(f"limit must be within 1..{MAX_PAGE}, got {limit}")
        if not layer_ids:
            return []
        here = spatial.point(lon, lat)
        geog = col(GeoFeaturePart.geog)
        nearest = (
            select(
                col(GeoFeaturePart.geo_feature_id).label("feature_id"),
                func.min(func.ST_Distance(geog, here)).label("distance_m"),
            )
            .where(col(GeoFeaturePart.geo_layer_id).in_(layer_ids), func.ST_DWithin(geog, here, radius_m))
            .group_by(col(GeoFeaturePart.geo_feature_id))
            .subquery()
        )
        stmt = (
            select(GeoFeature, nearest.c.distance_m)
            .join(nearest, nearest.c.feature_id == col(GeoFeature.id))
            .order_by(nearest.c.distance_m, col(GeoFeature.id))
            .limit(limit)
        )
        return [NearbyFeature(feature, float(d)) for feature, d in self.session.execute(stmt)]


class ProjectPartRepository(BaseRepository[ProjectPart]):
    model = ProjectPart
    natural_key: ClassVar[tuple[str, ...]] = ("data_source_id", "source_ref")
