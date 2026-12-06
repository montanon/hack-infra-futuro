import { OUTCOMES, tallyOutcomes } from "@/map/outcomes";
import type { Outcome, OutcomeTally } from "@/map/outcomes";
import type { Project } from "@/map/project";

/**
 * Aggregating the projects onto a grid whose cells are a constant size *on screen*.
 *
 * A symbol measured in metres (what the first version drew) covers more and more pixels as the
 * camera pulls back, which is how tens of thousands of circles became one mass over central
 * Chile. A grid
 * cell that is always ~`CELL_PIXELS` px wide inverts that: pull back and projects merge into
 * one counted symbol, come in and the cell splits until each symbol is a single project.
 *
 * Pure and free of deck.gl, so it is unit-testable without a GL context.
 */

/** How wide a cell is on screen. Bigger means fewer, further-apart symbols. */
export const CELL_PIXELS = 56;

const EARTH_CIRCUMFERENCE_M = 40_075_016.686;

/**
 * From here in, the map draws the projects themselves: a cell would hold one anyway. A zoom
 * band edge (a multiple of `ZOOM_BAND`, HIF-237), so the switch happens exactly where a band
 * starts and a band is never half clusters, half points.
 */
export const POINT_ZOOM = 12;

export interface ProjectCluster {
  /** Mean position of its projects — a symbol sits on its projects, not on a cell corner. */
  position: [number, number];
  count: number;
  projects: Project[];
  /** Set only when the cell holds exactly one project, which is then drawn and picked as itself. */
  project?: Project | undefined;
  dominant: Outcome;
  outcomes: OutcomeTally;
}

/** How wide the whole world is, in pixels, at this zoom (the Web Mercator tile pyramid). */
export function worldSizePixels(zoom: number): number {
  return 256 * 2 ** zoom;
}

/**
 * The **longitude** a cell spans at this zoom: `CELL_PIXELS` of the `256 * 2^zoom` pixels the
 * world is wide. Exact for longitude, which is linear in Mercator x.
 *
 * Latitude is not: a degree of latitude covers `1/cos(lat)` as many pixels, so a cell 4.9°
 * tall is ~56 px at Arica and ~93 px at Punta Arenas. The grid therefore bins on projected
 * pixels (`toPixels`), not on degrees, and this function is only for sizing things that are
 * measured along a parallel.
 */
export function cellSizeDegrees(zoom: number, cellPixels = CELL_PIXELS): number {
  return (360 * cellPixels) / worldSizePixels(zoom);
}

/**
 * A position in Web Mercator screen pixels at this zoom, origin at the top-left of the world.
 *
 * The map draws on a globe (`mapStyle.ts`), where this is an approximation rather than the
 * projection in use: below about zoom 5 MapLibre's globe deviates visibly from Mercator. It is
 * the right approximation anyway — it is monotonic in both axes and halves with every zoom
 * step, which is all the grid needs — but it does not claim to be the screen's own geometry.
 */
export function toPixels(position: readonly [number, number], zoom: number): [number, number] {
  const [lon, lat] = position;
  const world = worldSizePixels(zoom);
  const clamped = Math.max(-85.05112878, Math.min(85.05112878, lat));
  const sin = Math.sin((clamped * Math.PI) / 180);
  return [
    (world * (lon + 180)) / 360,
    world * (0.5 - Math.log((1 + sin) / (1 - sin)) / (4 * Math.PI)),
  ];
}

/** Metres on the ground per screen pixel at this zoom and latitude. */
export function metresPerPixel(zoom: number, latitude: number): number {
  return (EARTH_CIRCUMFERENCE_M * Math.cos((latitude * Math.PI) / 180)) / worldSizePixels(zoom);
}

/** Where a project sits in the unit square of the world (Web Mercator), computed once per array. */
interface Projected {
  nx: Float64Array;
  ny: Float64Array;
}

const projectedCache = new WeakMap<readonly Project[], Projected>();

function projectedFor(projects: readonly Project[]): Projected {
  const cached = projectedCache.get(projects);
  if (cached) return cached;
  const nx = new Float64Array(projects.length);
  const ny = new Float64Array(projects.length);
  projects.forEach((project, i) => {
    const [x, y] = toPixels(project.position, 0);
    nx[i] = x / 256;
    ny[i] = y / 256;
  });
  const projected = { nx, ny };
  projectedCache.set(projects, projected);
  return projected;
}

/** Cells per axis never exceed 2^20 at any zoom the map reaches, so `cx * STRIDE + cy` is exact. */
const KEY_STRIDE = 1 << 21;

/**
 * Groups the projects by grid cell. Order follows first appearance, so redraws are stable.
 *
 * The grid is anchored at the world origin and has no hysteresis, so two projects a few metres
 * apart that straddle a cell boundary stay two symbols — the known cost of grid clustering,
 * and the reason a symbol's count is a lower bound on what sits under the cursor, never a
 * claim about a radius.
 *
 * One pass over numeric cell keys (no string per project); the projection is cached per array.
 */
export function clusterProjects(projects: readonly Project[], zoom: number): ProjectCluster[] {
  const { nx, ny } = projectedFor(projects);
  const scale = worldSizePixels(zoom) / CELL_PIXELS;
  const slots = new Map<number, number>();
  const buckets: Project[][] = [];
  for (let i = 0; i < projects.length; i += 1) {
    const key = Math.floor((nx[i] ?? 0) * scale) * KEY_STRIDE + Math.floor((ny[i] ?? 0) * scale);
    const slot = slots.get(key);
    const project = projects[i];
    if (project === undefined) continue;
    if (slot === undefined) {
      slots.set(key, buckets.length);
      buckets.push([project]);
    } else buckets[slot]?.push(project);
  }
  return buckets.map(toCluster);
}

function toCluster(projects: Project[]): ProjectCluster {
  const count = projects.length;
  const outcomes = tallyOutcomes(projects);
  let lonSum = 0;
  let latSum = 0;
  for (const project of projects) {
    lonSum += project.position[0];
    latSum += project.position[1];
  }
  return {
    position: [lonSum / count, latSum / count],
    count,
    projects,
    project: count === 1 ? projects[0] : undefined,
    dominant: dominantFromTally(outcomes),
    outcomes,
  };
}

function dominantFromTally(tally: OutcomeTally): Outcome {
  return OUTCOMES.reduce((best, outcome) => (tally[outcome] > tally[best] ? outcome : best));
}

/** The clusters for a project set and zoom band, kept for the last few bands per set. */
const CACHED_BANDS = 6;
const clusterCache = new WeakMap<readonly Project[], Map<number, ProjectCluster[]>>();

export function clustersFor(projects: readonly Project[], band: number): ProjectCluster[] {
  let bands = clusterCache.get(projects);
  if (!bands) {
    bands = new Map();
    clusterCache.set(projects, bands);
  }
  const hit = bands.get(band);
  if (hit) {
    // Re-insert so the Map's order is least-recently-used first.
    bands.delete(band);
    bands.set(band, hit);
    return hit;
  }
  const clusters = clusterProjects(projects, band);
  bands.set(band, clusters);
  if (bands.size > CACHED_BANDS) {
    const oldest = bands.keys().next();
    if (oldest.done !== true) bands.delete(oldest.value);
  }
  return clusters;
}
