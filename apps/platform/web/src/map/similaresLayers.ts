/**
 * The similares consulta's result on the map (HIF-150): one ring per located similar around its
 * inventory point, and one line back to the consulted point, ringed by expediente coverage
 * (`full` highlighted, `sin_expediente` muted).
 *
 * Drawn by deck.gl, like the inventory, never by MapLibre layers (HIF-188). MapLibre drapes its
 * own circle layers on the 3D terrain, while the inventory is a deck.gl scatterplot on the
 * overlay's plane: with the default pitch and any relief the two drift apart by pixels, mostly
 * upwards, and one project reads as two. A deck.gl scatterplot with the inventory's alignment
 * (pixel units, flat on the map, the same 2D position) lands on the very same point.
 *
 * One overlay per map, its layers rewritten on every consulta: a re-run replaces the result, it
 * never accumulates. `clearSimilaresResult` takes the overlay off the map. A result with located
 * similars frames the whole set (consulted point included); an empty or coordinate-less result
 * draws nothing and never forces the camera.
 *
 * Pure factories (`createSimilaresLayers`, `similaresBounds`) stay free of map instances so they
 * are unit-testable; `drawSimilaresResult`/`clearSimilaresResult` are the only map-touching edge.
 */
import { LineLayer, ScatterplotLayer } from "@deck.gl/layers";
import { MapLibreOverlay } from "@deck.gl/maplibre";
import type { Map as MaplibreMap } from "maplibre-gl";

import type { Similar } from "@/api/client";
import { MAX_POINT_RADIUS_PIXELS } from "@/map/projectLayers";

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

/** Space between the inventory point and its ring, so the point's own colour stays visible. */
export const RING_GAP_PIXELS = 4;

type Rgba = [number, number, number, number];

/** Coverage is the honest signal of the report: `full` carries the ink, the rest is muted. */
const FULL_COLOR: Rgba = [232, 89, 12, 255];
const MUTED_COLOR: Rgba = [140, 150, 160, 200];
const LINE_COLOR: Rgba = [124, 135, 148, 200];
const FULL_RING_WIDTH = 2.5;
const MUTED_RING_WIDTH = 1.5;

/** One located similar: where its inventory point is, and how much of its expediente we hold. */
export interface SimilarMarker {
  id_expediente: string;
  coverage: string;
  /** 2D, exactly as the inventory positions its points: the same plane, the same pixel. */
  position: [number, number];
}

/** A line from the consulted point (at its terrain height) to one similar's ring. */
export interface SimilarLine {
  id_expediente: string;
  source: [number, number, number];
  target: [number, number];
}

/**
 * Only a surveyed point counts as a location: a similar without one cannot be drawn. The API
 * omits the coordinate keys entirely for unsurveyed rows, so at runtime they are `undefined`,
 * not `null` — and anything non-finite would become a NaN corner that MapLibre's `fitBounds`
 * rejects with a throw (HIF-159). Only finite numbers pass.
 */
function located(similars: readonly Similar[]): SimilarMarker[] {
  const out: SimilarMarker[] = [];
  for (const s of similars) {
    const { lon, lat } = s;
    if (typeof lon !== "number" || typeof lat !== "number") continue;
    if (!Number.isFinite(lon) || !Number.isFinite(lat)) continue;
    out.push({
      id_expediente: s.id_expediente,
      coverage: s.expediente_coverage,
      position: [lon, lat],
    });
  }
  return out;
}

function isFull(marker: SimilarMarker): boolean {
  return marker.coverage === "full";
}

/**
 * The deck.gl layers for one consulta: lines under rings. `consultedElevation` lifts the lines'
 * start to the terrain height under the consulted point's pin (a MapLibre marker, which stands
 * on the terrain); the rings stay on the inventory's plane.
 */
export function createSimilaresLayers(
  point: ConsultaPoint,
  similars: readonly Similar[],
  consultedElevation = 0
): [LineLayer<SimilarLine>, ScatterplotLayer<SimilarMarker>] {
  const markers = located(similars);
  const lines: SimilarLine[] = markers.map((m) => ({
    id_expediente: m.id_expediente,
    source: [point.lng, point.lat, consultedElevation],
    target: m.position,
  }));
  return [
    new LineLayer<SimilarLine>({
      id: SIMILARES_LINES_LAYER_ID,
      data: lines,
      pickable: false,
      widthUnits: "pixels",
      getWidth: 1.5,
      getColor: LINE_COLOR,
      getSourcePosition: (l) => l.source,
      getTargetPosition: (l) => l.target,
    }),
    // The alignment props below are the inventory point layer's (`projectLayers.ts`); the test
    // pins them together, so the ring cannot drift off its point again.
    new ScatterplotLayer<SimilarMarker>({
      id: SIMILARES_MARKERS_LAYER_ID,
      data: markers,
      // A click on the ring falls through to the inventory point it surrounds.
      pickable: false,
      radiusUnits: "pixels",
      lineWidthUnits: "pixels",
      filled: false,
      stroked: true,
      getPosition: (m) => m.position,
      getRadius: MAX_POINT_RADIUS_PIXELS + RING_GAP_PIXELS,
      getLineWidth: (m) => (isFull(m) ? FULL_RING_WIDTH : MUTED_RING_WIDTH),
      getLineColor: (m) => (isFull(m) ? FULL_COLOR : MUTED_COLOR),
    }),
  ];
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
  const lngs = [point.lng, ...similarsLocated.map((s) => s.position[0])];
  const lats = [point.lat, ...similarsLocated.map((s) => s.position[1])];
  return [
    [Math.min(...lngs), Math.min(...lats)],
    [Math.max(...lngs), Math.max(...lats)],
  ];
}

/** The overlay each map's consulta draws on; absent until the first located result. */
const overlays = new WeakMap<MaplibreMap, MapLibreOverlay>();

/** Terrain height under the consulted point, exaggeration included; 0 with no terrain yet. */
function terrainElevation(map: MaplibreMap, point: ConsultaPoint): number {
  const elevation = map.queryTerrainElevation(point);
  return elevation !== null && Number.isFinite(elevation) ? elevation : 0;
}

/**
 * Draws (or redraws) the consulta's result. The first located result adds the overlay; every
 * later result rewrites its layers, so rings never accumulate. When at least one similar has
 * coordinates the camera frames the whole set.
 */
export function drawSimilaresResult(
  map: MaplibreMap,
  point: ConsultaPoint,
  similars: readonly Similar[]
): void {
  const bounds = similaresBounds(point, similars);
  let overlay = overlays.get(map);
  if (overlay === undefined && bounds !== null) {
    overlay = new MapLibreOverlay({ layers: [] });
    map.addControl(overlay);
    overlays.set(map, overlay);
  }
  overlay?.setProps({
    layers: createSimilaresLayers(point, similars, terrainElevation(map, point)),
  });
  if (bounds !== null) map.fitBounds(bounds, FIT_OPTIONS);
}

/** Takes the result off the map. A no-op when nothing was drawn. */
export function clearSimilaresResult(map: MaplibreMap): void {
  const overlay = overlays.get(map);
  if (overlay === undefined) return;
  map.removeControl(overlay);
  overlays.delete(map);
}
