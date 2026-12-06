/**
 * The similares consulta's result on the map (HIF-150): one GeoJSON source carries one marker
 * per located similar and one line back to the consulted point, drawn as a circle layer styled
 * by expediente coverage (`full` highlighted, `sin_expediente` muted) over a dashed line layer.
 *
 * One fixed source id, rewritten through `setData` on every consulta: a re-run replaces the
 * result, it never accumulates. `clearSimilaresResult` takes the layers and the source off the
 * map. A result with located similars frames the whole set (consulted point included); an empty
 * or coordinate-less result draws nothing and never forces the camera.
 *
 * Pure factories (`similaresFeatureCollection`, `similaresBounds`) stay free of map instances so
 * they are unit-testable; `drawSimilaresResult`/`clearSimilaresResult` are the only map-touching
 * edge and are tested through the FakeMap harness.
 */
import type { Feature, FeatureCollection } from "geojson";
import type {
  CircleLayerSpecification,
  GeoJSONSource,
  LineLayerSpecification,
  Map as MaplibreMap,
} from "maplibre-gl";

import type { Similar } from "@/api/client";

export const SIMILARES_SOURCE_ID = "similares-consulta";
export const SIMILARES_LINES_LAYER_ID = "similares-consulta-lines";
export const SIMILARES_MARKERS_LAYER_ID = "similares-consulta-markers";

/** The consulted point, in the map's own lng/lat order. */
export interface ConsultaPoint {
  lng: number;
  lat: number;
}

/** Southwest then northeast corner, the `fitBounds` shape. */
export type SimilaresBounds = [[number, number], [number, number]];

/** A gentle eased frame: padding for the floating panels, a cap so close points stay readable. */
export const FIT_OPTIONS = { padding: 80, maxZoom: 12, duration: 600 };

/** Coverage is the honest signal of the report: `full` carries the ink, the rest is muted. */
const FULL_COLOR = "#e8590c";
const MUTED_COLOR = "#8c96a0";
const LINE_COLOR = "#7c8794";
const STROKE_COLOR = "#14181d";

interface LocatedSimilar {
  id: string;
  lon: number;
  lat: number;
  coverage: string;
}

/**
 * Only a surveyed point counts as a location: a similar without one cannot be drawn. The API
 * omits the coordinate keys entirely for unsurveyed rows, so at runtime they are `undefined`,
 * not `null` — and anything non-finite would become a NaN corner that MapLibre's `fitBounds`
 * rejects with a throw (HIF-159). Only finite numbers pass.
 */
function located(similars: readonly Similar[]): LocatedSimilar[] {
  const out: LocatedSimilar[] = [];
  for (const s of similars) {
    const { lon, lat } = s;
    if (typeof lon !== "number" || typeof lat !== "number") continue;
    if (!Number.isFinite(lon) || !Number.isFinite(lat)) continue;
    out.push({ id: s.id_expediente, lon, lat, coverage: s.expediente_coverage });
  }
  return out;
}

/** Lines and markers for one consulta. Empty when no similar has coordinates. */
export function similaresFeatureCollection(
  point: ConsultaPoint,
  similars: readonly Similar[]
): FeatureCollection {
  const features: Feature[] = [];
  for (const s of located(similars)) {
    features.push({
      type: "Feature",
      geometry: {
        type: "LineString",
        coordinates: [
          [point.lng, point.lat],
          [s.lon, s.lat],
        ],
      },
      properties: { kind: "line", id_expediente: s.id },
    });
    features.push({
      type: "Feature",
      geometry: { type: "Point", coordinates: [s.lon, s.lat] },
      properties: { kind: "marker", id_expediente: s.id, coverage: s.coverage },
    });
  }
  return { type: "FeatureCollection", features };
}

/**
 * The frame for the whole set: consulted point plus every located similar. `null` when nothing
 * beyond the consulted point can be drawn — a lone point never forces the camera.
 */
export function similaresBounds(
  point: ConsultaPoint,
  similars: readonly Similar[]
): SimilaresBounds | null {
  const similarsLocated = located(similars);
  if (similarsLocated.length === 0) return null;
  const lngs = [point.lng, ...similarsLocated.map((s) => s.lon)];
  const lats = [point.lat, ...similarsLocated.map((s) => s.lat)];
  return [
    [Math.min(...lngs), Math.min(...lats)],
    [Math.max(...lngs), Math.max(...lats)],
  ];
}

/** A `match` on the feature's coverage: `full` gets one value, everything else the muted one. */
type CoverageExpression<T extends string | number> = [
  "match",
  ["get", "coverage"],
  "full",
  T,
  "sin_expediente",
  T,
  T,
];

function coverageMatch<T extends string | number>(full: T, muted: T): CoverageExpression<T> {
  return ["match", ["get", "coverage"], "full", full, "sin_expediente", muted, muted];
}

function linesLayer(): LineLayerSpecification {
  return {
    id: SIMILARES_LINES_LAYER_ID,
    type: "line",
    source: SIMILARES_SOURCE_ID,
    filter: ["==", ["get", "kind"], "line"],
    paint: {
      "line-color": LINE_COLOR,
      "line-width": 1.5,
      "line-opacity": 0.8,
      "line-dasharray": [2, 2],
    },
  };
}

function markersLayer(): CircleLayerSpecification {
  return {
    id: SIMILARES_MARKERS_LAYER_ID,
    type: "circle",
    source: SIMILARES_SOURCE_ID,
    filter: ["==", ["get", "kind"], "marker"],
    paint: {
      "circle-color": coverageMatch(FULL_COLOR, MUTED_COLOR),
      "circle-opacity": coverageMatch(0.95, 0.55),
      "circle-radius": coverageMatch(7, 5),
      "circle-stroke-width": 1.5,
      "circle-stroke-color": STROKE_COLOR,
    },
  };
}

/**
 * Draws (or redraws) the consulta's result. The first non-empty result adds the source and the
 * two layers; every later result rewrites the same source, so markers never accumulate. When at
 * least one similar has coordinates the camera frames the whole set.
 */
export function drawSimilaresResult(
  map: MaplibreMap,
  point: ConsultaPoint,
  similars: readonly Similar[]
): void {
  const data = similaresFeatureCollection(point, similars);
  const existing = map.getSource<GeoJSONSource>(SIMILARES_SOURCE_ID);
  if (existing !== undefined) {
    // Async in maplibre v6: the rewrite is queued in the worker; ordering is kept per source.
    void existing.setData(data);
  } else if (data.features.length > 0) {
    map.addSource(SIMILARES_SOURCE_ID, { type: "geojson", data });
    map.addLayer(linesLayer());
    map.addLayer(markersLayer());
  }
  const bounds = similaresBounds(point, similars);
  if (bounds !== null) map.fitBounds(bounds, FIT_OPTIONS);
}

/** Takes the result off the map: both layers, then the source. A no-op when nothing was drawn. */
export function clearSimilaresResult(map: MaplibreMap): void {
  if (map.getLayer(SIMILARES_MARKERS_LAYER_ID) !== undefined)
    map.removeLayer(SIMILARES_MARKERS_LAYER_ID);
  if (map.getLayer(SIMILARES_LINES_LAYER_ID) !== undefined)
    map.removeLayer(SIMILARES_LINES_LAYER_ID);
  if (map.getSource(SIMILARES_SOURCE_ID) !== undefined) map.removeSource(SIMILARES_SOURCE_ID);
}
