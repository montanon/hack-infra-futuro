import { describe, expect, it } from "vitest";

import { ZOOM_BAND, zoomBand } from "@/map/zoomBands";

describe("zoomBand", () => {
  it("is 1.5 zoom levels wide", () => {
    expect(ZOOM_BAND).toBe(1.5);
  });

  it("holds the representative zoom across a band", () => {
    expect(zoomBand(6.0)).toBe(6);
    expect(zoomBand(7.4)).toBe(6);
  });

  it("changes at the band edge", () => {
    expect(zoomBand(7.5)).toBe(7.5);
    expect(zoomBand(0)).toBe(0);
  });

  it("falls back to 0 for a non-finite zoom", () => {
    expect(zoomBand(Number.NaN)).toBe(0);
    expect(zoomBand(Number.POSITIVE_INFINITY)).toBe(0);
  });
});
