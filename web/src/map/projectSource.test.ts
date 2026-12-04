import { describe, expect, it } from "vitest";

import {
  SIMULATED_ATTRIBUTION,
  filedYear,
  loadProjects,
  normaliseStatus,
  toProject,
  toProjects,
  type SeiaRecord,
} from "./projectSource";

const record: SeiaRecord = {
  id: "1036",
  name: "Planta Integrada Productos Tissue",
  region: "Región Metropolitana de Santiago",
  comuna: "Talagante",
  instrument: "EIA",
  status: "Aprobado",
  filed: "02/04/1993",
  typology: "Industrias de celulosas, de pasta de papel y de papel",
  investmentMMUSD: 60,
  position: [-70.9, -33.66],
  url: "https://seia.sea.gob.cl/expediente/expediente.php?id_expediente=1036",
};

describe("toProject", () => {
  it("keeps what the map draws and carries no proponent", () => {
    const project = toProject(record);
    expect(project).toMatchObject({
      id: 1036,
      name: "Planta Integrada Productos Tissue",
      comuna: "Talagante",
      position: [-70.9, -33.66],
      status: "Aprobado",
      presentation: "EIA",
      year: 1993,
    });
    // The capture drops TITULAR; nothing downstream may reintroduce it.
    expect(JSON.stringify(project)).not.toContain("titular");
  });

  it("reads the year out of e-SEIA's dd/mm/yyyy", () => {
    expect(filedYear("31/07/1997")).toBe(1997);
    expect(filedYear("")).toBeNaN();
    expect(filedYear("1997-07-31")).toBeNaN();
  });

  it("treats anything other than EIA as a DIA, the common case", () => {
    expect(toProject({ ...record, instrument: "DIA" }).presentation).toBe("DIA");
    expect(toProject({ ...record, instrument: "" }).presentation).toBe("DIA");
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

describe("toProjects", () => {
  it("skips records the map cannot place instead of dropping the whole file", () => {
    const payload = [
      record,
      { ...record, id: "2", position: [] },
      { ...record, id: "3", filed: "" },
      { ...record, id: "4" },
    ];
    expect(toProjects(payload).map((p) => p.id)).toEqual([1036, 4]);
  });

  it("returns nothing for a payload that is not a list", () => {
    expect(toProjects({ data: [record] })).toEqual([]);
    expect(toProjects(null)).toEqual([]);
  });
});

describe("loadProjects", () => {
  const ok = (payload: unknown, captured?: string) => () => Promise.resolve({ payload, captured });

  it("uses the real capture and says when it was taken", async () => {
    const dataset = await loadProjects(ok([record], "2026-12-04"));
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
    const dataset = await loadProjects(ok([{ ...record, position: [] }]));
    expect(dataset.origin).toBe("simulated");
  });

  it("still serves the real projects when the capture date is unknown", async () => {
    const dataset = await loadProjects(ok([record]));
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
