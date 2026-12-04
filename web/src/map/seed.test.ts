import { describe, expect, it } from "vitest";

import { COMUNAS } from "@/map/comunas";
import { generateProjects, mulberry32 } from "@/map/seed";
import type { ProjectPresentation, ProjectSector, ProjectStatus } from "@/map/seed";
import { PROJECT_COUNT, YEAR_MAX, YEAR_MIN } from "@/map/seed";

// Same box as comunas.test.ts plus slack for the positional jitter.
const JITTERED_BBOX = { latMin: -56.7, latMax: -16.8, lonMin: -76.7, lonMax: -65.8 };

const STATUSES: readonly ProjectStatus[] = [
  "Aprobado",
  "En Calificación",
  "Rechazado",
  "Desistido",
];
const SECTORS: readonly ProjectSector[] = [
  "Energía",
  "Minería",
  "Inmobiliarios",
  "Saneamiento Ambiental",
  "Infraestructura de Transporte",
  "Infraestructura Hidráulica",
];
const PRESENTATIONS: readonly ProjectPresentation[] = ["DIA", "EIA"];

describe("mulberry32", () => {
  it("repeats the same sequence for the same seed", () => {
    const a = mulberry32(42);
    const b = mulberry32(42);
    const seqA = Array.from({ length: 10 }, () => a());
    const seqB = Array.from({ length: 10 }, () => b());
    expect(seqA).toEqual(seqB);
  });

  it("produces values in [0, 1)", () => {
    const rand = mulberry32(7);
    for (let i = 0; i < 1000; i++) {
      const v = rand();
      expect(v).toBeGreaterThanOrEqual(0);
      expect(v).toBeLessThan(1);
    }
  });
});

describe("generateProjects", () => {
  it("is deterministic for the same seed", () => {
    expect(generateProjects()).toEqual(generateProjects());
    expect(generateProjects(50, 123)).toEqual(generateProjects(50, 123));
  });

  it("changes with the seed", () => {
    const a = generateProjects(50, 1);
    const b = generateProjects(50, 2);
    expect(a).not.toEqual(b);
  });

  it("generates the default count with unique ids", () => {
    const projects = generateProjects();
    expect(projects).toHaveLength(PROJECT_COUNT);
    expect(new Set(projects.map((p) => p.id)).size).toBe(PROJECT_COUNT);
  });

  it("anchors every project to a known comuna inside Chile's bounding box", () => {
    const comunaNames = new Set(COMUNAS.map((c) => c.name));
    for (const p of generateProjects()) {
      expect(comunaNames).toContain(p.comuna);
      const [lon, lat] = p.position;
      expect(lat).toBeGreaterThanOrEqual(JITTERED_BBOX.latMin);
      expect(lat).toBeLessThanOrEqual(JITTERED_BBOX.latMax);
      expect(lon).toBeGreaterThanOrEqual(JITTERED_BBOX.lonMin);
      expect(lon).toBeLessThanOrEqual(JITTERED_BBOX.lonMax);
    }
  });

  it("uses only SEIA vocabulary for status, sector and presentation", () => {
    for (const p of generateProjects()) {
      expect(STATUSES).toContain(p.status);
      expect(SECTORS).toContain(p.sector);
      expect(PRESENTATIONS).toContain(p.presentation);
      expect(p.year).toBeGreaterThanOrEqual(YEAR_MIN);
      expect(p.year).toBeLessThanOrEqual(YEAR_MAX);
      expect(p.name.length).toBeGreaterThan(0);
    }
  });
});
