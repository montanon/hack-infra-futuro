import { HexagonLayer } from "@deck.gl/aggregation-layers";
import { ScatterplotLayer } from "@deck.gl/layers";

import { CELL_PIXELS, POINT_ZOOM, clusterProjects, metresPerPixel } from "@/map/clusters";
import type { ProjectCluster } from "@/map/clusters";
import { OUTCOME_COLORS } from "@/map/outcomes";
import type { Project } from "@/map/dataset";

/** Which deck.gl view of the projects is on the map. */
export type LayerMode = "points" | "density";

/** What the map emits when the user picks a feature. The card renders this. */
export type ProjectSelection =
  | { kind: "none" }
  | { kind: "project"; project: Project }
  | { kind: "cluster"; count: number; projects: Project[] };

export { POINT_ZOOM };

/** Light-to-dark ramp for the density view. */
export const HEXAGON_COLOR_RANGE: [number, number, number][] = [
  [230, 243, 255],
  [158, 202, 225],
  [107, 174, 214],
  [66, 146, 198],
  [33, 113, 181],
  [8, 81, 156],
];

/**
 * Symbols are sized in screen pixels, not metres: a radius in metres is what let one project
 * cover a province when the camera pulled back (HIF-8).
 */
export const POINT_RADIUS_PIXELS = 4;
/**
 * Kernel-only projects (HIF-167) are drawn smaller and translucent: present so a similares
 * marker never lands on emptiness, but never with a validated project's visual weight — the
 * SEA never validated their declared coordinates.
 */
export const UNVALIDATED_RADIUS_PIXELS = 3;
export const UNVALIDATED_FILL_ALPHA = 90;
export const MAX_CLUSTER_RADIUS_PIXELS = 17;
/** Below this zoom the symbols are too small for an outline to be anything but noise. */
export const STROKE_ZOOM = 9;
/** Reference latitude for the hexagon radius — roughly the middle of Chile's populated span. */
const HEX_REFERENCE_LATITUDE = -35;

export interface ProjectLayerHandlers {
  onSelect?: (selection: ProjectSelection) => void;
}

/** Area, not radius, carries the count: doubling the projects doubles the ink. */
export function clusterRadiusPixels(count: number): number {
  if (count <= 1) return POINT_RADIUS_PIXELS;
  return Math.min(MAX_CLUSTER_RADIUS_PIXELS, POINT_RADIUS_PIXELS * Math.sqrt(count));
}

/**
 * A hexagon the size of a grid cell at this zoom. HexagonLayer takes metres, so the cell is
 * converted at a fixed reference latitude — the radius is one number for the whole country,
 * which a single fixed radius (the first version's 15 km) also was, except that one never
 * followed the camera at all.
 */
export function hexagonRadiusMetres(zoom: number): number {
  return CELL_PIXELS * metresPerPixel(zoom, HEX_REFERENCE_LATITUDE);
}

function isNullableString(value: unknown): value is string | null {
  return typeof value === "string" || value === null;
}

function isNullableNumber(value: unknown): value is number | null {
  return typeof value === "number" || value === null;
}

function isProject(value: unknown): value is Project {
  if (typeof value !== "object" || value === null) return false;
  const v = value as Record<string, unknown>;
  return (
    typeof v.id === "number" &&
    typeof v.name === "string" &&
    isNullableString(v.comuna) &&
    Array.isArray(v.position) &&
    typeof v.status === "string" &&
    isNullableString(v.sector) &&
    isNullableNumber(v.year) &&
    typeof v.locationUnvalidated === "boolean"
  );
}

interface HexBin {
  count: number;
  points: Project[];
}

/** HexagonLayer pick objects carry `count` and (with CPU aggregation) `points`. */
function readHexBin(value: unknown): HexBin | undefined {
  if (typeof value !== "object" || value === null) return undefined;
  const v = value as Record<string, unknown>;
  if (typeof v.count !== "number") return undefined;
  const points = Array.isArray(v.points) ? v.points.filter(isProject) : [];
  return { count: v.count, points };
}

function isCluster(value: unknown): value is ProjectCluster {
  if (typeof value !== "object" || value === null) return false;
  const v = value as Record<string, unknown>;
  return typeof v.count === "number" && Array.isArray(v.projects);
}

/** A cell holding one project is that project, so the reader gets the project card. */
function selectCluster(cluster: ProjectCluster): ProjectSelection {
  if (cluster.project) return { kind: "project", project: cluster.project };
  return { kind: "cluster", count: cluster.count, projects: cluster.projects };
}

function clusterLayer(
  projects: readonly Project[],
  zoom: number,
  onSelect?: (selection: ProjectSelection) => void
): ScatterplotLayer<ProjectCluster> {
  const clusters = clusterProjects(projects, zoom);
  return new ScatterplotLayer<ProjectCluster>({
    id: "projects-clusters",
    data: clusters,
    pickable: true,
    autoHighlight: true,
    radiusUnits: "pixels",
    stroked: zoom >= STROKE_ZOOM,
    lineWidthUnits: "pixels",
    getLineWidth: 1,
    opacity: 0.8,
    getPosition: (cluster) => cluster.position,
    getRadius: (cluster) => clusterRadiusPixels(cluster.count),
    getFillColor: (cluster) => OUTCOME_COLORS[cluster.dominant],
    getLineColor: [15, 23, 32, 180],
    onClick: (info) => {
      const object: unknown = info.object;
      if (isCluster(object)) onSelect?.(selectCluster(object));
      return true;
    },
  });
}

function pointLayer(
  projects: readonly Project[],
  zoom: number,
  onSelect?: (selection: ProjectSelection) => void
): ScatterplotLayer<Project> {
  return new ScatterplotLayer<Project>({
    id: "projects-points",
    data: projects,
    pickable: true,
    autoHighlight: true,
    radiusUnits: "pixels",
    getRadius: POINT_RADIUS_PIXELS,
    stroked: zoom >= STROKE_ZOOM,
    lineWidthUnits: "pixels",
    getLineWidth: 1,
    opacity: 0.8,
    getPosition: (p) => p.position,
    getFillColor: (p) => OUTCOME_COLORS[p.status],
    getLineColor: [15, 23, 32, 180],
    onClick: (info) => {
      const object: unknown = info.object;
      if (isProject(object)) onSelect?.({ kind: "project", project: object });
      return true;
    },
  });
}

/**
 * Kernel-only projects get their own layer, drawn first (under the validated ink) at every
 * zoom and in every mode: they are never aggregated into cluster counts or density hexagons,
 * because an aggregate symbol coloured by its dominant outcome would give them a validated
 * project's visual weight (HIF-167). Muted — smaller, translucent — but always exactly where
 * the kernel puts them, so a similares marker never lands on an empty map.
 */
function unvalidatedLayer(
  projects: readonly Project[],
  onSelect?: (selection: ProjectSelection) => void
): ScatterplotLayer<Project> {
  return new ScatterplotLayer<Project>({
    id: "projects-unvalidated",
    data: projects,
    pickable: true,
    autoHighlight: true,
    radiusUnits: "pixels",
    getRadius: UNVALIDATED_RADIUS_PIXELS,
    stroked: true,
    lineWidthUnits: "pixels",
    getLineWidth: 1,
    opacity: 0.8,
    getPosition: (p) => p.position,
    getFillColor: (p) => [...OUTCOME_COLORS[p.status], UNVALIDATED_FILL_ALPHA],
    getLineColor: [15, 23, 32, 120],
    onClick: (info) => {
      const object: unknown = info.object;
      if (isProject(object)) onSelect?.({ kind: "project", project: object });
      return true;
    },
  });
}

/**
 * Pure layer factory: builds the deck.gl layer list for a project set at a given zoom. Kept
 * free of React and map instances so it is unit-testable without a GL context.
 *
 * In `points` mode the zoom decides what a symbol stands for: pulled back, one symbol per
 * grid cell sized by its count and coloured by its dominant outcome; from `POINT_ZOOM` in,
 * the projects themselves.
 */
export function createProjectLayers(
  projects: readonly Project[],
  mode: LayerMode,
  zoom: number,
  handlers: ProjectLayerHandlers = {}
): (ScatterplotLayer<Project> | ScatterplotLayer<ProjectCluster> | HexagonLayer<Project>)[] {
  const { onSelect } = handlers;
  const unvalidated = projects.filter((p) => p.locationUnvalidated);
  // Keep the caller's array untouched when there is nothing to split out.
  const validated =
    unvalidated.length === 0 ? projects : projects.filter((p) => !p.locationUnvalidated);
  const muted: (
    ScatterplotLayer<Project> | ScatterplotLayer<ProjectCluster> | HexagonLayer<Project>
  )[] = unvalidated.length > 0 ? [unvalidatedLayer(unvalidated, onSelect)] : [];
  if (mode === "density") {
    return [
      ...muted,
      new HexagonLayer<Project>({
        id: "projects-density",
        data: validated,
        pickable: true,
        autoHighlight: true,
        // CPU aggregation keeps `points` in the pick info (GPU bins report counts only)
        // and works the same on any device at this data size.
        gpuAggregation: false,
        radius: hexagonRadiusMetres(zoom),
        coverage: 0.9,
        extruded: false,
        getPosition: (p) => p.position,
        colorRange: HEXAGON_COLOR_RANGE,
        onClick: (info) => {
          const bin = readHexBin(info.object);
          if (bin) onSelect?.({ kind: "cluster", count: bin.count, projects: bin.points });
          return true;
        },
      }),
    ];
  }
  if (zoom >= POINT_ZOOM) return [...muted, pointLayer(validated, zoom, onSelect)];
  return [...muted, clusterLayer(validated, zoom, onSelect)];
}
