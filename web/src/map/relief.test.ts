import { describe, expect, it } from "vitest";

import {
  CHILE_MAX_ELEVATION_M,
  HILLSHADE_SOURCE_ID,
  COLOR_RELIEF_LAYER_ID,
  HILLSHADE_LAYER_ID,
  buildReliefSpec,
  elevationStops,
  resolveInsertBefore,
} from "./relief";
import { MAPTERHORN_TILEJSON_URL, TERRAIN_SOURCE_ID } from "./mapStyle";

describe("buildReliefSpec", () => {
  it("uses a hillshade DEM source separate from the 3D terrain source", () => {
    const spec = buildReliefSpec();
    // One source for both makes MapLibre warn and lowers render quality.
    expect(spec.hillshadeSourceId).not.toBe(TERRAIN_SOURCE_ID);
    expect(spec.hillshadeSourceId).toBe(HILLSHADE_SOURCE_ID);
    expect(spec.hillshadeSource.type).toBe("raster-dem");
    expect(spec.hillshadeSource.url).toBe(MAPTERHORN_TILEJSON_URL);
  });

  it("shades from several directions in one layer, anchored to the map", () => {
    const paint = buildReliefSpec().hillshadeLayer.paint ?? {};
    // Stacking hillshade layers was the pre-5.5 workaround; one pass replaces it.
    expect(paint["hillshade-method"]).toBe("multidirectional");
    expect(paint["hillshade-illumination-anchor"]).toBe("map");
  });

  it("softens the shading with translucent cool shadows and warm highlights", () => {
    const paint = buildReliefSpec().hillshadeLayer.paint ?? {};
    for (const key of ["hillshade-shadow-color", "hillshade-highlight-color"] as const) {
      // Pure black/white is the other harshness lever: both need alpha.
      expect(paint[key]).toMatch(/^rgba\(/);
    }
  });

  it("takes the hillshade intensity from the caller", () => {
    expect(buildReliefSpec({ intensity: 0.8 }).hillshadeLayer.paint?.["hillshade-exaggeration"]).toBe(0.8);
  });

  it("clamps the intensity to the range the UI slider offers", () => {
    expect(buildReliefSpec({ intensity: 5 }).hillshadeLayer.paint?.["hillshade-exaggeration"]).toBe(1);
    expect(buildReliefSpec({ intensity: -1 }).hillshadeLayer.paint?.["hillshade-exaggeration"]).toBe(0);
  });

  it("tints by height with an interpolate ramp over the elevation expression", () => {
    const paint = buildReliefSpec().colorReliefLayer.paint ?? {};
    const ramp = paint["color-relief-color"] as unknown[];
    expect(ramp[0]).toBe("interpolate");
    expect(ramp[1]).toEqual(["linear"]);
    // `["elevation"]` is only valid inside color-relief-color.
    expect(ramp[2]).toEqual(["elevation"]);
  });

  it("covers Chile from sea level to Ojos del Salado with rising stops", () => {
    const stops = elevationStops();
    expect(stops[0]).toBe(0);
    expect(stops.at(-1)).toBeGreaterThanOrEqual(CHILE_MAX_ELEVATION_M);
    for (let i = 1; i < stops.length; i++) expect(stops[i]).toBeGreaterThan(stops[i - 1]!);
  });

  it("keeps the tint translucent so the basemap stays readable", () => {
    const opacity = buildReliefSpec().colorReliefLayer.paint?.["color-relief-opacity"];
    expect(opacity).toBeGreaterThan(0);
    expect(opacity).toBeLessThan(1);
  });

  it("names both layers so they can be toggled later", () => {
    const spec = buildReliefSpec();
    expect(spec.hillshadeLayer.id).toBe(HILLSHADE_LAYER_ID);
    expect(spec.colorReliefLayer.id).toBe(COLOR_RELIEF_LAYER_ID);
    expect(spec.hillshadeLayer.source).toBe(spec.hillshadeSourceId);
    expect(spec.colorReliefLayer.source).toBe(spec.hillshadeSourceId);
  });
});

describe("resolveInsertBefore", () => {
  // The layer ids OpenFreeMap's styles actually ship, in order.
  const openFreeMapLayers = [
    "background",
    "water",
    "landcover_glacier",
    "landuse_residential",
    "landcover_wood",
    "waterway",
    "water_name",
    "building",
    "aeroway-runway",
    "highway_minor",
    "label_country",
  ];

  it("puts relief under the buildings, roads and labels of the basemap", () => {
    expect(resolveInsertBefore(openFreeMapLayers)).toBe("building");
  });

  it("falls back to the first road layer when a style has no buildings", () => {
    expect(resolveInsertBefore(["background", "water", "highway_minor", "label_country"])).toBe("highway_minor");
  });

  it("returns undefined for a style with nothing to sit under, so relief goes on top", () => {
    expect(resolveInsertBefore(["background", "water"])).toBeUndefined();
    expect(resolveInsertBefore([])).toBeUndefined();
  });
});
