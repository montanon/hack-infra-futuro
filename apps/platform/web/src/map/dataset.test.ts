import { describe, expect, it, vi } from "vitest";

import { loadProjectDataset, toProjects, yearRange } from "@/map/dataset";

const GOOD_PAYLOAD = {
  columns: [
    "id",
    "name",
    "lon",
    "lat",
    "instrument",
    "status",
    "comuna",
    "sector",
    "year",
    "location_suspect",
    "location_unvalidated",
  ],
  comunas: ["Cerrillos", "Arica"],
  sectors: ["Energía"],
  rows: [
    [1, "Parque Fotovoltaico", -70.7, -33.5, "DIA", "aprobado", 0, 0, 2020, false, false],
    [2, "Planta Desaladora", -70.3, -18.5, "EIA", "no_aprobado", 1, null, null, false, false],
    [3, "Sin ícono", -70.1, -20, "DIA", null, null, null, 1999, false, false],
    [4, "Sin estilo alguno", -70.0, -21.0, null, null, null, null, null, false, false],
    // The Mirador Santa Sofía defect (HIF-70): continental land use in the open Pacific.
    [5, "Mirador Santa Sofía", -76.547776, -33.361024, "DIA", "aprobado", 0, 0, 2021, true, false],
    // HIF-167: a kernel-only project — real, but its declared location was never SEA-validated.
    [6, "Solo Kernel", -71.5, -30.2, "DIA", "no_aprobado", null, null, 2014, false, true],
  ],
};

const GOOD_MANIFEST = {
  capture_date: "2026-12-05",
  scope: "Projects with a validated location only, not every SEIA project.",
  sources: [
    {
      publisher: "SEA",
      licence: "No licence stated.",
      attribution: "Servicio de Evaluación Ambiental, e-SEIA",
    },
    { publisher: "SMA", licence: "cc-nc", attribution: "Superintendencia del Medio Ambiente" },
  ],
  counts: { total: 6, location_suspect: 1, location_unvalidated: 1 },
};

function fetchJsonFor(payload: unknown, manifest: unknown): (path: string) => Promise<unknown> {
  return (path: string) => {
    if (path.endsWith("projects.json")) return Promise.resolve(payload);
    if (path.endsWith("manifest.json")) return Promise.resolve(manifest);
    return Promise.reject(new Error(`unexpected path ${path}`));
  };
}

describe("toProjects", () => {
  it("decodes a good payload into typed projects", () => {
    const projects = toProjects(GOOD_PAYLOAD);
    expect(projects).toHaveLength(5);
    expect(projects[0]).toEqual({
      id: 1,
      name: "Parque Fotovoltaico",
      position: [-70.7, -33.5],
      instrument: "DIA",
      status: "aprobado",
      comuna: "Cerrillos",
      sector: "Energía",
      year: 2020,
      locationUnvalidated: false,
    });
  });

  it("carries null comuna, sector and year rather than inventing a value", () => {
    const projects = toProjects(GOOD_PAYLOAD);
    const desaladora = projects.find((p) => p.id === 2)!;
    expect(desaladora.sector).toBeNull();
    expect(desaladora.year).toBeNull();
    expect(desaladora.status).toBe("no_aprobado");
  });

  it("marks a project with no status icon as unknown, never a guess", () => {
    const projects = toProjects(GOOD_PAYLOAD);
    const noIcon = projects.find((p) => p.id === 3)!;
    expect(noIcon.status).toBe("unknown");
  });

  it("keeps a project with no instrument at all: unknown instrument is data, not a defect", () => {
    const projects = toProjects(GOOD_PAYLOAD);
    const noStyle = projects.find((p) => p.id === 4)!;
    expect(noStyle.instrument).toBeNull();
    expect(noStyle.status).toBe("unknown");
  });

  it("excludes rows the pipeline flagged as location_suspect from what the map draws", () => {
    const projects = toProjects(GOOD_PAYLOAD);
    expect(projects).toHaveLength(5);
    expect(projects.find((p) => p.id === 5)).toBeUndefined();
  });

  it("keeps kernel-only rows, flagged as unvalidated — drawn muted, never dropped (HIF-167)", () => {
    const projects = toProjects(GOOD_PAYLOAD);
    const kernelOnly = projects.find((p) => p.id === 6)!;
    expect(kernelOnly.locationUnvalidated).toBe(true);
    expect(kernelOnly.comuna).toBeNull();
    expect(kernelOnly.sector).toBeNull();
    expect(kernelOnly.year).toBe(2014);
    // A validated row is never re-flagged.
    expect(projects[0]!.locationUnvalidated).toBe(false);
  });

  it("fails loudly (an empty array) when the columns have changed shape", () => {
    const changed = { ...GOOD_PAYLOAD, columns: ["id", "name", "lon", "lat"] };
    expect(toProjects(changed)).toEqual([]);
  });

  it("has nothing to offer for a payload that is not the expected shape at all", () => {
    expect(toProjects({ nonsense: true })).toEqual([]);
    expect(toProjects(null)).toEqual([]);
  });
});

describe("loadProjectDataset", () => {
  it("loads the projects and the manifest's attribution, scope and capture date", async () => {
    const dataset = await loadProjectDataset(fetchJsonFor(GOOD_PAYLOAD, GOOD_MANIFEST));
    expect(dataset.projects).toHaveLength(5);
    expect(dataset.captured).toBe("2026-12-05");
    expect(dataset.scope).toContain("not every SEIA project");
    expect(dataset.attribution).toContain("Servicio de Evaluación Ambiental");
    expect(dataset.attribution).toContain("Superintendencia del Medio Ambiente");
  });

  it("rejects when the dataset's shape has changed, instead of returning an empty map", async () => {
    const changed = { ...GOOD_PAYLOAD, columns: ["id", "name"] };
    await expect(loadProjectDataset(fetchJsonFor(changed, GOOD_MANIFEST))).rejects.toThrow();
  });

  it("surfaces the manifest's count of rows hidden pending location verification", async () => {
    const dataset = await loadProjectDataset(fetchJsonFor(GOOD_PAYLOAD, GOOD_MANIFEST));
    expect(dataset.locationSuspectCount).toBe(1);
  });

  it("surfaces the manifest's count of unvalidated rows, so the UI can disclose them", async () => {
    const dataset = await loadProjectDataset(fetchJsonFor(GOOD_PAYLOAD, GOOD_MANIFEST));
    expect(dataset.locationUnvalidatedCount).toBe(1);
  });

  it("rejects a manifest that carries no unvalidated-location count", async () => {
    const noCount: Record<string, unknown> = {
      ...GOOD_MANIFEST,
      counts: { total: 6, location_suspect: 1 },
    };
    await expect(loadProjectDataset(fetchJsonFor(GOOD_PAYLOAD, noCount))).rejects.toThrow();
  });

  it("rejects a manifest that carries no suspect-location count", async () => {
    const noCounts: Record<string, unknown> = { ...GOOD_MANIFEST };
    delete noCounts.counts;
    await expect(loadProjectDataset(fetchJsonFor(GOOD_PAYLOAD, noCounts))).rejects.toThrow();
  });

  it("rejects when the manifest is missing or malformed", async () => {
    await expect(loadProjectDataset(fetchJsonFor(GOOD_PAYLOAD, { oops: true }))).rejects.toThrow();
  });

  it("rejects when the fetch itself fails", async () => {
    const failing = vi.fn().mockRejectedValue(new Error("network down"));
    await expect(loadProjectDataset(failing)).rejects.toThrow("network down");
  });
});

describe("yearRange", () => {
  it("is the span of the known years, ignoring projects with none", () => {
    const projects = toProjects(GOOD_PAYLOAD);
    expect(yearRange(projects)).toEqual([1999, 2020]);
  });

  it("is a sane pair for an empty set, not ±Infinity", () => {
    const now = new Date().getFullYear();
    expect(yearRange([])).toEqual([now, now]);
  });
});
