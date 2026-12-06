import { describe, expect, it } from "vitest";

import { ALL_OUTCOMES_FILTER, filterProjects, sectorsByFrequency } from "@/map/projectFilters";
import type { ProjectFilter } from "@/map/projectFilters";
import type { Project } from "@/map/dataset";

function project(
  id: number,
  partial: Partial<Pick<Project, "status" | "sector" | "year">> = {}
): Project {
  return {
    id,
    name: `Proyecto ${String(id)}`,
    comuna: "Cerrillos",
    position: [-70.7, -33.5],
    status: "aprobado",
    sector: "Energía",
    instrument: "DIA",
    year: 2024,
    locationUnvalidated: false,
    ...partial,
  };
}

function filter(partial: Partial<ProjectFilter> = {}): ProjectFilter {
  return {
    outcomes: ALL_OUTCOMES_FILTER,
    sector: null,
    years: [1992, 2026],
    includeUnknownYear: true,
    ...partial,
  };
}

describe("filterProjects", () => {
  it("keeps everything when nothing is narrowed", () => {
    const projects = [project(1), project(2, { status: "no_aprobado" })];
    expect(filterProjects(projects, filter())).toHaveLength(2);
  });

  it("keeps only the chosen outcomes", () => {
    const projects = [
      project(1, { status: "aprobado" }),
      project(2, { status: "no_aprobado" }),
      project(3, { status: "en_calificacion" }),
    ];

    const kept = filterProjects(projects, filter({ outcomes: new Set(["no_aprobado"]) }));

    expect(kept.map((p) => p.id)).toEqual([2]);
  });

  it("draws nothing when the reader has unchecked every outcome", () => {
    const projects = [project(1), project(2)];
    expect(filterProjects(projects, filter({ outcomes: new Set() }))).toEqual([]);
  });

  it("keeps only the chosen sector", () => {
    const projects = [project(1, { sector: "Energía" }), project(2, { sector: "Minería" })];

    const kept = filterProjects(projects, filter({ sector: "Minería" }));

    expect(kept.map((p) => p.id)).toEqual([2]);
  });

  it("keeps the years inside the range, both ends included", () => {
    const projects = [
      project(1, { year: 2011 }),
      project(2, { year: 2012 }),
      project(3, { year: 2020 }),
      project(4, { year: 2021 }),
    ];

    const kept = filterProjects(projects, filter({ years: [2012, 2020] }));

    expect(kept.map((p) => p.id)).toEqual([2, 3]);
  });

  it("reads a reversed range the way the reader meant it", () => {
    const projects = [project(1, { year: 2015 }), project(2, { year: 2024 })];
    expect(filterProjects(projects, filter({ years: [2020, 2010] })).map((p) => p.id)).toEqual([1]);
  });

  it("keeps a project with no known year when unknown years are included", () => {
    const projects = [project(1, { year: null }), project(2, { year: 2024 })];

    const kept = filterProjects(
      projects,
      filter({ years: [2020, 2025], includeUnknownYear: true })
    );

    expect(kept.map((p) => p.id)).toEqual([1, 2]);
  });

  it("drops a project with no known year when unknown years are excluded", () => {
    const projects = [project(1, { year: null }), project(2, { year: 2024 })];

    const kept = filterProjects(
      projects,
      filter({ years: [2020, 2025], includeUnknownYear: false })
    );

    expect(kept.map((p) => p.id)).toEqual([2]);
  });
});

describe("sectorsByFrequency", () => {
  it("lists the sectors present, the most common first", () => {
    const projects = [
      project(1, { sector: "Minería" }),
      project(2, { sector: "Energía" }),
      project(3, { sector: "Energía" }),
    ];

    expect(sectorsByFrequency(projects)).toEqual([
      { sector: "Energía", count: 2 },
      { sector: "Minería", count: 1 },
    ]);
  });

  it("breaks a tie alphabetically, so the list does not reshuffle between loads", () => {
    const projects = [project(1, { sector: "Minería" }), project(2, { sector: "Energía" })];

    expect(sectorsByFrequency(projects).map((s) => s.sector)).toEqual(["Energía", "Minería"]);
  });

  it("offers nothing to choose from when there are no projects", () => {
    expect(sectorsByFrequency([])).toEqual([]);
  });

  it("leaves out a project with no sector, instead of inventing a label for it", () => {
    const projects = [project(1, { sector: null }), project(2, { sector: "Energía" })];

    expect(sectorsByFrequency(projects)).toEqual([{ sector: "Energía", count: 1 }]);
  });
});
