import { describe, expect, it } from "vitest";

import { SCREENS } from "./screens";

describe("the screen list", () => {
  it("starts with the map and has unique ids", () => {
    expect(SCREENS[0]?.id).toBe("mapa");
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
