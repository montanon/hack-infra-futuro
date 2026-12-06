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
/**
 * From `POINT_ZOOM` in, a project grows a pixel per zoom step from this size up to the cap:
 * at city zoom a 4 px dot was too small to hit on a trackpad or a phone (HIF-183), while the
 * aggregated symbols further out keep `POINT_RADIUS_PIXELS` so the country view stays legible.
 */
export const CITY_POINT_RADIUS_PIXELS = 5;
export const MAX_POINT_RADIUS_PIXELS = 9;
/** How much a symbol grows under the cursor, and how long it takes to get there. */
export const HOVER_GROW_PIXELS = 3;
export const HOVER_TRANSITION_MS = 120;
/**
 * The click (and hover) tolerance around the cursor: wider than the drawn dot at every zoom
 * points are shown, so a near miss still lands on the project (HIF-183).
 */
export const PICKING_RADIUS_PIXELS = 8;
/** Below this zoom the symbols are too small for an outline to be anything but noise. */
export const STROKE_ZOOM = 9;
/** Reference latitude for the hexagon radius — roughly the middle of Chile's populated span. */
const HEX_REFERENCE_LATITUDE = -35;

export interface ProjectLayerHandlers {
  onSelect?: (selection: ProjectSelection) => void;
  /** The `hoverKeyOf` of the symbol under the cursor, drawn a little bigger. */
  hovered?: string | null;
}

/** A project's radius once projects are drawn one by one, growing with the zoom up to a cap. */
export function pointRadiusPixels(zoom: number): number {
  const steps = Math.max(0, zoom - POINT_ZOOM);
  return Math.min(MAX_POINT_RADIUS_PIXELS, CITY_POINT_RADIUS_PIXELS + steps);
}

/** Unvalidated projects stay smaller than validated ones at the same zoom (HIF-167). */
function unvalidatedRadiusPixels(zoom: number): number {
  return Math.max(UNVALIDATED_RADIUS_PIXELS, pointRadiusPixels(zoom) - 2);
}

function grown(radius: number, key: string, hovered: string | null): number {
  return key === hovered ? radius + HOVER_GROW_PIXELS : radius;
}

const RADIUS_TRANSITION = { getRadius: HOVER_TRANSITION_MS };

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

function projectKey(project: Project): string {
  return `project:${String(project.id)}`;
}

function clusterKey(cluster: ProjectCluster): string {
  return cluster.project
    ? projectKey(cluster.project)
    : `cluster:${String(cluster.position[0])},${String(cluster.position[1])}`;
}

/**
 * A stable key for the symbol under the cursor, or null when it is not one that grows: a
 * project, or an aggregate (a cell holding one project shares that project's key).
 */
export function hoverKeyOf(object: unknown): string | null {
  if (isProject(object)) return projectKey(object);
  if (isCluster(object)) return clusterKey(object);
  return null;
}

/**
 * The layers are rebuilt on every hover change (HIF-183). deck.gl regenerates every attribute
 * when a layer gets a new `data` array, so the same input must yield the same arrays: the
 * split and the clustering are cached per input instead of recomputed per hover.
 */
const splits = new WeakMap<
  readonly Project[],
  { validated: readonly Project[]; unvalidated: Project[] }
>();

function splitByValidation(projects: readonly Project[]) {
  let split = splits.get(projects);
  if (split === undefined) {
    const unvalidated = projects.filter((p) => p.locationUnvalidated);
    // Keep the caller's array untouched when there is nothing to split out.
    const validated =
      unvalidated.length === 0 ? projects : projects.filter((p) => !p.locationUnvalidated);
    split = { validated, unvalidated };
    splits.set(projects, split);
  }
  return split;
}

let lastClusters: {
  projects: readonly Project[];
  zoom: number;
  clusters: ProjectCluster[];
} | null = null;

function clustersFor(projects: readonly Project[], zoom: number): ProjectCluster[] {
  if (lastClusters?.projects !== projects || lastClusters.zoom !== zoom) {
    lastClusters = { projects, zoom, clusters: clusterProjects(projects, zoom) };
  }
  return lastClusters.clusters;
}

/** A cell holding one project is that project, so the reader gets the project card. */
function selectCluster(cluster: ProjectCluster): ProjectSelection {
  if (cluster.project) return { kind: "project", project: cluster.project };
  return { kind: "cluster", count: cluster.count, projects: cluster.projects };
}

function clusterLayer(
  projects: readonly Project[],
  zoom: number,
  hovered: string | null,
  onSelect?: (selection: ProjectSelection) => void
): ScatterplotLayer<ProjectCluster> {
  const clusters = clustersFor(projects, zoom);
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
    getRadius: (cluster) => grown(clusterRadiusPixels(cluster.count), clusterKey(cluster), hovered),
    updateTriggers: { getRadius: [zoom, hovered] },
    transitions: RADIUS_TRANSITION,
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
  hovered: string | null,
  onSelect?: (selection: ProjectSelection) => void
): ScatterplotLayer<Project> {
  const radius = pointRadiusPixels(zoom);
  return new ScatterplotLayer<Project>({
    id: "projects-points",
    data: projects,
    pickable: true,
    autoHighlight: true,
    radiusUnits: "pixels",
    getRadius: (p) => grown(radius, projectKey(p), hovered),
    updateTriggers: { getRadius: [zoom, hovered] },
    transitions: RADIUS_TRANSITION,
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
  zoom: number,
  hovered: string | null,
  onSelect?: (selection: ProjectSelection) => void
): ScatterplotLayer<Project> {
  const radius = unvalidatedRadiusPixels(zoom);
  return new ScatterplotLayer<Project>({
    id: "projects-unvalidated",
    data: projects,
    pickable: true,
    autoHighlight: true,
    radiusUnits: "pixels",
    getRadius: (p) => grown(radius, projectKey(p), hovered),
    updateTriggers: { getRadius: [zoom, hovered] },
    transitions: RADIUS_TRANSITION,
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
  const { onSelect, hovered = null } = handlers;
  const { validated, unvalidated } = splitByValidation(projects);
  const muted: (
    ScatterplotLayer<Project> | ScatterplotLayer<ProjectCluster> | HexagonLayer<Project>
  )[] = unvalidated.length > 0 ? [unvalidatedLayer(unvalidated, zoom, hovered, onSelect)] : [];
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
  if (zoom >= POINT_ZOOM) return [...muted, pointLayer(validated, zoom, hovered, onSelect)];
  return [...muted, clusterLayer(validated, zoom, hovered, onSelect)];
}
