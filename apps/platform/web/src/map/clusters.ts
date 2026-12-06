import { dominantOutcome, tallyOutcomes } from "@/map/outcomes";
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

/** The zoom granularity the grid reacts to. */
export const ZOOM_STEP = 0.5;

/**
 * The camera's zoom, snapped to `ZOOM_STEP`. A drag reports a continuous zoom; regridding
 * tens of thousands of projects on every one of those frames would stutter the gesture that
 * asked for it,
 * and the picture does not change for a hundredth of a zoom level anyway.
 */
export function quantiseZoom(zoom: number, step = ZOOM_STEP): number {
  return Math.round(zoom / step) * step;
}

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

/**
 * Groups the projects by grid cell. Order follows first appearance, so redraws are stable.
 *
 * The grid is anchored at the world origin and has no hysteresis, so two projects a few metres
 * apart that straddle a cell boundary stay two symbols — the known cost of grid clustering,
 * and the reason a symbol's count is a lower bound on what sits under the cursor, never a
 * claim about a radius.
 */
export function clusterProjects(projects: readonly Project[], zoom: number): ProjectCluster[] {
  const cells = new Map<string, Project[]>();
  for (const project of projects) {
    const [x, y] = toPixels(project.position, zoom);
    const key = `${String(Math.floor(x / CELL_PIXELS))}:${String(Math.floor(y / CELL_PIXELS))}`;
    const bucket = cells.get(key);
    if (bucket) bucket.push(project);
    else cells.set(key, [project]);
  }
  return [...cells.values()].map(toCluster);
}

function toCluster(projects: Project[]): ProjectCluster {
  const count = projects.length;
  const [lonSum, latSum] = projects.reduce(
    ([lon, lat], project) => [lon + project.position[0], lat + project.position[1]],
    [0, 0]
  );
  return {
    position: [lonSum / count, latSum / count],
    count,
    projects,
    project: count === 1 ? projects[0] : undefined,
    // `projects` is never empty here, so there is always a dominant outcome.
    dominant: dominantOutcome(projects) ?? "unknown",
    outcomes: tallyOutcomes(projects),
  };
}
