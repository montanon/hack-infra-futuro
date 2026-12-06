import { describe, expect, it } from "vitest";

import {
  CELL_PIXELS,
  ZOOM_STEP,
  cellSizeDegrees,
  clusterProjects,
  quantiseZoom,
  toPixels,
} from "@/map/clusters";
import type { Project } from "@/map/dataset";
import type { Outcome } from "@/map/outcomes";

function at(lon: number, lat: number, id: number, status: Outcome = "aprobado"): Project {
  return {
    id,
    name: `Proyecto ${String(id)}`,
    comuna: "Cerrillos",
    position: [lon, lat],
    status,
    sector: "Energía",
    instrument: "DIA",
    year: 2024,
    locationUnvalidated: false,
  };
}

describe("cellSizeDegrees", () => {
  it("is the span a fixed number of screen pixels covers at that zoom", () => {
    // Web Mercator: the world is 256 * 2^zoom pixels wide, so CELL_PIXELS covers this much
    // longitude. The point of a constant screen size is that symbols never merge as you pull out.
    expect(cellSizeDegrees(4)).toBeCloseTo((360 * CELL_PIXELS) / (256 * 2 ** 4), 6);
  });

  it("halves with every zoom step in, so the grid follows the camera", () => {
    expect(cellSizeDegrees(7)).toBeCloseTo(cellSizeDegrees(6) / 2, 6);
  });
});

describe("quantiseZoom", () => {
  it("snaps the camera's zoom to a step, so a drag does not regrid every frame", () => {
    expect(quantiseZoom(6.2345)).toBe(6);
    expect(quantiseZoom(6.3)).toBe(6.5);
    expect(quantiseZoom(11.2)).toBe(11);
  });

  it("is unchanged by a nudge that stays inside the same step", () => {
    expect(ZOOM_STEP).toBeGreaterThan(0.02);
    expect(quantiseZoom(6.1)).toBe(quantiseZoom(6.12));
  });
});

describe("clusterProjects", () => {
  it("merges projects that fall in the same cell into one counted symbol", () => {
    const cell = cellSizeDegrees(4);
    const projects = [at(-70.7, -33.5, 1), at(-70.7 + cell / 10, -33.5 + cell / 10, 2)];

    const clusters = clusterProjects(projects, 4);

    expect(clusters).toHaveLength(1);
    expect(clusters[0]?.count).toBe(2);
    expect(clusters[0]?.projects).toHaveLength(2);
  });

  it("separates them again once the cell is small enough", () => {
    const apart = cellSizeDegrees(4) / 4;
    const projects = [at(-70.7, -33.5, 1), at(-70.7 + apart, -33.5, 2)];

    expect(clusterProjects(projects, 4)).toHaveLength(1);
    // Four zoom steps in, the cell is 16 times smaller and the two no longer share one.
    expect(clusterProjects(projects, 8)).toHaveLength(2);
  });

  it("places the symbol at the mean of its projects, not at a cell corner", () => {
    const cell = cellSizeDegrees(5);
    const projects = [at(-70.7, -33.5, 1), at(-70.7 + cell / 4, -33.5 + cell / 4, 2)];

    const [cluster] = clusterProjects(projects, 5);

    expect(cluster?.position[0]).toBeCloseTo(-70.7 + cell / 8, 9);
    expect(cluster?.position[1]).toBeCloseTo(-33.5 + cell / 8, 9);
  });

  it("carries the single project of a lone cell, so it can be drawn and picked as itself", () => {
    const [cluster] = clusterProjects([at(-70.7, -33.5, 7)], 5);

    expect(cluster?.count).toBe(1);
    expect(cluster?.project?.id).toBe(7);
  });

  it("has no single project to offer once a cell holds several", () => {
    const cell = cellSizeDegrees(5);
    const [cluster] = clusterProjects([at(-70.7, -33.5, 1), at(-70.7 + cell / 10, -33.5, 2)], 5);

    expect(cluster?.project).toBeUndefined();
  });

  it("keeps the outcome a reader can see: the dominant one and the full tally", () => {
    const cell = cellSizeDegrees(4);
    const projects = [
      at(-70.7, -33.5, 1, "no_aprobado"),
      at(-70.7 + cell / 10, -33.5, 2, "aprobado"),
      at(-70.7 + cell / 9, -33.5, 3, "aprobado"),
    ];

    const [cluster] = clusterProjects(projects, 4);

    expect(cluster?.dominant).toBe("aprobado");
    expect(cluster?.outcomes.aprobado).toBe(2);
    expect(cluster?.outcomes.no_aprobado).toBe(1);
  });

  it("is stable: the same projects in a different order give the same cells", () => {
    const cell = cellSizeDegrees(6);
    const a = at(-70.7, -33.5, 1);
    const b = at(-70.7 + cell / 10, -33.5, 2);
    const c = at(-70.7 + cell * 5, -33.5, 3);

    const forward = clusterProjects([a, b, c], 6).map((k) => k.count);
    const backward = clusterProjects([c, b, a], 6).map((k) => k.count);

    expect(forward.toSorted()).toEqual(backward.toSorted());
  });

  it("has nothing to draw for no projects", () => {
    expect(clusterProjects([], 5)).toEqual([]);
  });
});

/**
 * A degree of latitude is not a constant number of pixels: at Punta Arenas it covers 1.66
 * times what it covers at Arica. A grid binned on degrees would cluster the south harder than
 * the north, so the same screen distance must give the same answer at either end of Chile.
 */
describe("clusterProjects — the same answer at both ends of the country", () => {
  /** How much latitude a given pixel distance covers, at this latitude. By bisection. */
  function latitudeSpanOfPixels(lat: number, zoom: number, pixels: number): number {
    const [, y] = toPixels([-70.7, lat], zoom);
    let inside = lat;
    let outside = -84;
    for (let i = 0; i < 80; i += 1) {
      const mid = (inside + outside) / 2;
      if (toPixels([-70.7, mid], zoom)[1] - y > pixels) outside = mid;
      else inside = mid;
    }
    return lat - inside;
  }

  it("covers less latitude per cell in the far south — why it does not bin on degrees", () => {
    const north = latitudeSpanOfPixels(-18.5, 6, CELL_PIXELS);
    const south = latitudeSpanOfPixels(-53.1, 6, CELL_PIXELS);

    // cos(53.1)/cos(18.5) ≈ 0.63: binning on a single degree span would have made a southern
    // cell ~60% taller on screen than a northern one, clustering Magallanes harder than Arica.
    expect(south / north).toBeCloseTo(0.63, 1);
  });

  it("splits a pair just over one cell apart, wherever in Chile they are", () => {
    for (const lat of [-18.5, -33.5, -53.1]) {
      const span = latitudeSpanOfPixels(lat, 6, CELL_PIXELS * 1.01);
      const pair = [at(-70.7, lat, 1), at(-70.7, lat - span, 2)];

      expect(clusterProjects(pair, 6)).toHaveLength(2);
    }
  });
});

describe("clusterProjects — the known limit of a grid", () => {
  it("leaves two projects on opposite sides of a boundary as two symbols", () => {
    // The grid is anchored at the world origin, so nearness alone does not merge: a count is
    // a lower bound on what is under the cursor, never a claim about a radius. Documented
    // here so the limit is visible rather than discovered on the map.
    const cellLon = cellSizeDegrees(6);
    // Cell boundaries run from the antimeridian, where Mercator x is 0.
    const boundary = Math.ceil((-70.7 + 180) / cellLon) * cellLon - 180;
    const metre = 1e-5;
    const pair = [at(boundary - metre, -33.5, 1), at(boundary + metre, -33.5, 2)];

    expect(clusterProjects(pair, 6)).toHaveLength(2);
  });
});
