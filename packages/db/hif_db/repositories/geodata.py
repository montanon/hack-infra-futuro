"""Repositories for geodata layers, features and project footprints (design §5.10), and the "features of
these layers near a point" query (Q4) over the subdivided parts."""

from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from typing import ClassVar, override

from geoalchemy2 import Geography
from sqlalchemy import Select, cast, delete, func, insert, select, tuple_
from sqlmodel import col

from hif_db import spatial
from hif_db.models import GeoFeature, GeoFeaturePart, GeoLayer, ProjectPart
from hif_db.models._base import SRID
from hif_db.models.geodata import PART_MAX_VERTICES
from hif_db.repository import BaseRepository, UpsertResult

MAX_PAGE = 500


@dataclass(frozen=True)
class NearbyFeature:
    feature: GeoFeature
    distance_m: float  # to the feature's nearest part: 0 when the point is inside it


class GeoLayerRepository(BaseRepository[GeoLayer]):
    model = GeoLayer
    natural_key: ClassVar[tuple[str, ...]] = ("slug",)


class GeoFeatureRepository(BaseRepository[GeoFeature]):
    """A feature's parts are derived from its geometry, and kept in step here: writing a feature that is
    new, or whose content hash changed (or that has none), rebuilds its parts in the same transaction."""

    model = GeoFeature
    natural_key: ClassVar[tuple[str, ...]] = ("geo_layer_id", "source_ref")

    @override
    def _write(self, objs: Iterable[GeoFeature], *, update: bool) -> UpsertResult:
        given = list(objs)
        keys = [(f.geo_layer_id, f.source_ref) for f in given]
        before = self._hashes(keys)
        result = super()._write(given, update=update)
        # insert_missing never touches a stored row, so only its new features need parts.
        changed = [
            key
            for key, f in zip(keys, given, strict=True)
            if key not in before or (update and (f.content_sha256 is None or before[key] != f.content_sha256))
        ]
        self.refresh_parts(self._ids(changed))
        return result

    def _hashes(self, keys: Sequence[tuple[int, str]]) -> dict[tuple[int, str], str | None]:
        if not keys:
            return {}
        found = self.session.execute(
            select(col(GeoFeature.geo_layer_id), col(GeoFeature.source_ref), col(GeoFeature.content_sha256)).where(
                tuple_(col(GeoFeature.geo_layer_id), col(GeoFeature.source_ref)).in_(keys)
            )
        )
        return {(layer, ref): sha for layer, ref, sha in found}

    def _ids(self, keys: Sequence[tuple[int, str]]) -> list[int]:
        if not keys:
            return []
        return list(
            self.session.scalars(
                select(col(GeoFeature.id)).where(
                    tuple_(col(GeoFeature.geo_layer_id), col(GeoFeature.source_ref)).in_(keys)
                )
            )
        )

    def refresh_parts(self, feature_ids: Sequence[int]) -> int:
        """Rebuild the features' parts from their geometry (``ST_Subdivide`` of the geometry made valid,
        as geography; the stored ``geom`` is untouched); how many parts they now have."""
        if not feature_ids:
            return 0
        self.session.execute(delete(GeoFeaturePart).where(col(GeoFeaturePart.geo_feature_id).in_(feature_ids)))
        # A self-intersecting polygon (common in public layers) would stop ST_Subdivide for the batch.
        valid = func.ST_MakeValid(col(GeoFeature.geom))
        pieces = cast(func.ST_Subdivide(valid, PART_MAX_VERTICES), Geography(srid=SRID))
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
        stmt = self.near_stmt(layer_ids, lon, lat, radius_m).limit(limit)
        return [NearbyFeature(feature, float(d)) for feature, d in self.session.execute(stmt)]

    def near_stmt(self, layer_ids: Sequence[int], lon: float, lat: float, radius_m: float) -> Select[GeoFeature, float]:
        """The query behind ``near``, unlimited."""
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
        return (
            select(GeoFeature, nearest.c.distance_m)
            .join(nearest, nearest.c.feature_id == col(GeoFeature.id))
            .order_by(nearest.c.distance_m, col(GeoFeature.id))
        )


class ProjectPartRepository(BaseRepository[ProjectPart]):
    model = ProjectPart
    natural_key: ClassVar[tuple[str, ...]] = ("data_source_id", "source_ref")
