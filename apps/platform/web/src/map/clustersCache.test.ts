import { describe, expect, it } from "vitest";

import { clustersFor } from "@/map/clusters";
import type { Project } from "@/map/project";
import { ALL_OUTCOMES_FILTER, filterProjects } from "@/map/projectFilters";
import { createProjectLayers } from "@/map/projectLayers";

function project(id: number): Project {
  return {
    id,
    name: `P${String(id)}`,
    position: [-70 + id * 0.5, -33 - id * 0.5],
    instrument: null,
    status: "aprobado",
    comuna: null,
    sector: null,
    year: 2020,
    seiaId: id,
  };
}

const projects = [1, 2, 3, 4, 5].map(project);

describe("cluster cache", () => {
  it("returns the same array for the same set and band, including after other bands", () => {
    const first = clustersFor(projects, 3);
    clustersFor(projects, 4.5);
    clustersFor(projects, 6);
    expect(clustersFor(projects, 3)).toBe(first);
  });

  it("keeps the data array when only the hover changes", () => {
    const a = createProjectLayers(projects, "points", 6, { hovered: null });
    const b = createProjectLayers(projects, "points", 6, { hovered: "project:1" });
    expect(a[0]?.props.data).toBe(b[0]?.props.data);
  });
});

describe("filterProjects identity", () => {
  it("returns the same array when the filter excludes nothing", () => {
    const result = filterProjects(projects, {
      outcomes: ALL_OUTCOMES_FILTER,
      sector: null,
      years: [1900, 2100],
      includeUnknownYear: true,
    });
    expect(result).toBe(projects);
  });
});
