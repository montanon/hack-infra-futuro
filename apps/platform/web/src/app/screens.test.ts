import { describe, expect, it } from "vitest";

import { SCREENS } from "./screens";

describe("the screen list", () => {
  it("lists the landing page and the three tabs in order, with unique ids", () => {
    expect(SCREENS.map((s) => s.label).slice(0, 4)).toEqual([
      "Inicio",
      "Ciudadanos",
      "Titulares de proyectos",
      "Mapa de proyectos",
    ]);
    const ids = SCREENS.map((s) => s.id);
    expect(new Set(ids).size).toBe(ids.length);
  });

  it("offers the component gallery in development builds only", () => {
    expect(SCREENS.some((s) => s.id === "galeria")).toBe(import.meta.env.DEV);
  });

  it("has no similares screen of its own: the report lives inside the map view (HIF-46)", () => {
    expect(SCREENS.some((s) => s.id === "similares")).toBe(false);
  });
});
