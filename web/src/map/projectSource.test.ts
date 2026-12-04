import type { Project } from "@/map/seed";
import { describe, expect, it } from "vitest";

import {
  SIMULATED_ATTRIBUTION,
  loadProjects,
  normaliseStatus,
  toProjects,
  yearRange,
} from "./projectSource";

const payload = {
  columns: [
    "id",
    "name",
    "region",
    "comuna",
    "status",
    "typology",
    "isEIA",
    "year",
    "lon",
    "lat",
    "investmentMMUSD",
  ],
  regions: ["Región Metropolitana de Santiago"],
  comunas: ["San Bernardo"],
  statuses: ["Aprobado"],
  typologies: ["Oleoductos, gasoductos"],
  projects: [[31, "Gasoducto Gas Andes", 0, 0, 0, 0, 1, 1993, -70.72181, -33.56219, 60]],
};

const clone = (): typeof payload => structuredClone(payload);

describe("toProjects", () => {
  it("decodes a positional row through the string tables", () => {
    const [project] = toProjects(payload);
    expect(project).toMatchObject({
      id: 31,
      name: "Gasoducto Gas Andes",
      comuna: "San Bernardo",
      position: [-70.72181, -33.56219],
      status: "Aprobado",
      sector: "Oleoductos, gasoductos",
      presentation: "EIA",
      year: 1993,
    });
    // The capture drops TITULAR; nothing downstream may reintroduce it.
    expect(JSON.stringify(project)).not.toContain("itular");
  });

  it("reads anything but a 1 in the instrument column as a DIA, the common case", () => {
    const p = clone();
    p.projects[0]![6] = 0;
    expect(toProjects(p)[0]!.presentation).toBe("DIA");
  });

  it("skips a row the map cannot place instead of dropping the file", () => {
    const p = clone();
    p.projects = [
      [1, "sin punto", 0, 0, 0, 0, 0, 1993, null as unknown as number, -33],
      [2, "sin año", 0, 0, 0, 0, 0, null as unknown as number, -70, -33],
      ...p.projects,
    ];
    expect(toProjects(p).map((x) => x.id)).toEqual([31]);
  });

  it("leaves a field blank rather than guessing when an index is out of range", () => {
    const p = clone();
    p.projects[0]![3] = 99;
    expect(toProjects(p)[0]!.comuna).toBe("");
  });

  it("refuses a payload whose columns have moved, rather than mis-reading them", () => {
    const p = clone();
    p.columns = [...p.columns].reverse();
    expect(toProjects(p)).toEqual([]);
  });

  it("returns nothing for a payload of the wrong shape", () => {
    expect(toProjects([{ id: 1 }])).toEqual([]);
    expect(toProjects(null)).toEqual([]);
    expect(toProjects({ columns: [], projects: [] })).toEqual([]);
  });
});

describe("normaliseStatus", () => {
  it("passes through the statuses e-SEIA really returns", () => {
    for (const status of ["Aprobado", "Rechazado", "No Admitido a Tramitación", "Caducado"]) {
      expect(normaliseStatus(status)).toBe(status);
    }
  });

  it("parks an unknown status rather than colouring it as approved", () => {
    expect(normaliseStatus("Totalmente Nuevo")).toBe("No calificado");
  });
});

describe("loadProjects", () => {
  const ok = (payload: unknown, captured?: string) => () => Promise.resolve({ payload, captured });

  it("uses the real capture and says when it was taken", async () => {
    const dataset = await loadProjects(ok(payload, "2026-12-04"));
    expect(dataset.origin).toBe("seia");
    expect(dataset.projects).toHaveLength(1);
    expect(dataset.captured).toBe("2026-12-04");
    expect(dataset.attribution).toContain("Servicio de Evaluación Ambiental");
  });

  it("falls back to generated projects, labelled as simulated, when the file is missing", async () => {
    // A figure from invented data must never be presented as a fact (AGENTS.md rule 10).
    const dataset = await loadProjects(() => Promise.reject(new Error("HTTP 404")));
    expect(dataset.origin).toBe("simulated");
    expect(dataset.attribution).toBe(SIMULATED_ATTRIBUTION);
    expect(dataset.projects.length).toBeGreaterThan(0);
  });

  it("falls back when the file is there but holds nothing usable", async () => {
    const dataset = await loadProjects(ok({ ...payload, projects: [] }));
    expect(dataset.origin).toBe("simulated");
  });

  it("still serves the real projects when the capture date is unknown", async () => {
    const dataset = await loadProjects(ok(payload));
    expect(dataset.origin).toBe("seia");
    expect(dataset.captured).toBeUndefined();
    expect(dataset.attribution).not.toContain("captured");
  });

  it("never throws at the caller, whatever the network does", async () => {
    await expect(loadProjects(() => Promise.reject(new Error("offline")))).resolves.toMatchObject({
      origin: "simulated",
    });
  });
});

describe("yearRange", () => {
  it("spans the filing years it was given", () => {
    expect(yearRange([{ year: 1993 } as Project, { year: 2024 } as Project])).toEqual([1993, 2024]);
  });

  it("names the empty case instead of folding to ±Infinity", () => {
    // Before the dataset lands the slider would otherwise get min=Infinity, max=-Infinity.
    const [lo, hi] = yearRange([]);
    expect(Number.isFinite(lo)).toBe(true);
    expect(Number.isFinite(hi)).toBe(true);
    expect(lo).toBe(hi);
  });
});
