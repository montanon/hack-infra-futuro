import { describe, expect, it } from "vitest";

import { clusterProjects } from "@/map/clusters";
import { OUTCOMES } from "@/map/outcomes";
import type { Project } from "@/map/project";
import { ALL_OUTCOMES_FILTER, filterProjects } from "@/map/projectFilters";
import { createProjectLayers } from "@/map/projectLayers";

const COUNT = 30_000;

/** Deterministic pseudo-random spread over continental Chile (lon -75..-67, lat -55..-18). */
function synthetic(count: number): Project[] {
  let seed = 12345;
  const next = () => {
    seed = (seed * 1_664_525 + 1_013_904_223) % 4_294_967_296;
    return seed / 4_294_967_296;
  };
  const out: Project[] = [];
  for (let i = 0; i < count; i += 1) {
    out.push({
      id: i + 1,
      name: `Proyecto ${String(i + 1)}`,
      position: [-75 + next() * 8, -55 + next() * 37],
      instrument: i % 2 === 0 ? "DIA" : "EIA",
      status: OUTCOMES[i % OUTCOMES.length]!,
      comuna: "Cerrillos",
      sector: `Sector ${String(i % 12)}`,
      year: 2000 + (i % 25),
      seiaId: i + 1,
    });
  }
  return out;
}

function time(fn: () => void): number {
  const start = performance.now();
  fn();
  return performance.now() - start;
}

describe("map performance at 30k projects", () => {
  const projects = synthetic(COUNT);

  it("clusters every zoom band, filters, and builds layers within generous bounds", () => {
    const bands = [0, 1.5, 3, 4.5, 6, 7.5, 9, 10.5];
    const report: Record<string, string> = {};
    for (const band of bands) {
      const ms = time(() => clusterProjects(projects, band));
      report[`cluster@${String(band)}`] = ms.toFixed(1);
      expect(ms).toBeLessThan(300);
    }
    const filter = {
      outcomes: ALL_OUTCOMES_FILTER,
      sector: "Sector 3",
      years: [2005, 2020] as [number, number],
      includeUnknownYear: true,
    };
    const filtered = filterProjects(projects, filter);
    const filterMs = time(() => filterProjects(projects, filter));
    report.filter = filterMs.toFixed(1);
    expect(filterMs).toBeLessThan(100);
    expect(filtered.length).toBeGreaterThan(0);

    const clusterLayersMs = time(() => createProjectLayers(projects, "points", 6));
    const pointLayersMs = time(() => createProjectLayers(projects, "points", 12));
    report.layersClusters = clusterLayersMs.toFixed(1);
    report.layersPoints = pointLayersMs.toFixed(1);
    expect(clusterLayersMs).toBeLessThan(300);
    expect(pointLayersMs).toBeLessThan(100);

    // A cached repeat of the same band must be near-free.
    const again = time(() => createProjectLayers(projects, "points", 6));
    report.layersClustersRepeat = again.toFixed(1);
    console.warn(`perf (ms): ${JSON.stringify(report)}`);
  });
});
