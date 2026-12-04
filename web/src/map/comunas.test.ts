import { describe, expect, it } from "vitest";

import { COMUNAS } from "@/map/comunas";

// Mainland Chile + nearby islands (Isla de Pascua/Juan Fernández are excluded).
const CHILE_BBOX = { latMin: -56.5, latMax: -17.0, lonMin: -76.5, lonMax: -66.0 };

const REGIONAL_CAPITALS = [
  "Arica",
  "Iquique",
  "Antofagasta",
  "Copiapó",
  "La Serena",
  "Valparaíso",
  "Santiago",
  "Rancagua",
  "Talca",
  "Chillán",
  "Concepción",
  "Temuco",
  "Valdivia",
  "Puerto Montt",
  "Coyhaique",
  "Punta Arenas",
];

describe("comunas data", () => {
  it("covers all 16 regions", () => {
    const regions = new Set(COMUNAS.map((c) => c.region));
    expect(regions.size).toBe(16);
  });

  it("includes every regional capital", () => {
    const names = new Set(COMUNAS.map((c) => c.name));
    for (const capital of REGIONAL_CAPITALS) {
      expect(names).toContain(capital);
    }
  });

  it("has unique codes", () => {
    const codes = COMUNAS.map((c) => c.code);
    expect(new Set(codes).size).toBe(codes.length);
  });

  it("places every point inside Chile's bounding box", () => {
    for (const c of COMUNAS) {
      expect(c.lat, `${c.name} lat`).toBeGreaterThanOrEqual(CHILE_BBOX.latMin);
      expect(c.lat, `${c.name} lat`).toBeLessThanOrEqual(CHILE_BBOX.latMax);
      expect(c.lon, `${c.name} lon`).toBeGreaterThanOrEqual(CHILE_BBOX.lonMin);
      expect(c.lon, `${c.name} lon`).toBeLessThanOrEqual(CHILE_BBOX.lonMax);
    }
  });
});
