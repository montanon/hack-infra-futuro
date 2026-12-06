import { describe, expect, it } from "vitest";

import { SCREENS } from "./screens";

describe("the screen list", () => {
  it("starts with the landing page, then the map, and has unique ids", () => {
    expect(SCREENS.map((s) => s.id).slice(0, 2)).toEqual(["inicio", "mapa"]);
    const ids = SCREENS.map((s) => s.id);
    expect(new Set(ids).size).toBe(ids.length);
  });

  it("offers the component gallery in development builds only", () => {
    expect(SCREENS.some((s) => s.id === "galeria")).toBe(import.meta.env.DEV);
  });
});
