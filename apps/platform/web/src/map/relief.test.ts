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
import { TERRAIN_SOURCE_ID, buildChileMapStyle } from "./mapStyle";

describe("buildReliefSpec", () => {
  it("uses a hillshade DEM source separate from the 3D terrain source", () => {
    const spec = buildReliefSpec();
    // One source for both makes MapLibre warn and lowers render quality.
    expect(spec.hillshadeSourceId).not.toBe(TERRAIN_SOURCE_ID);
    expect(spec.hillshadeSourceId).toBe(HILLSHADE_SOURCE_ID);
    expect(spec.hillshadeSource.type).toBe("raster-dem");
    // Its own source with the terrain's tiles: no TileJSON round trip, and the same elevation.
    expect(spec.hillshadeSource).toEqual(buildChileMapStyle().terrainSource);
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
    expect(
      buildReliefSpec({ intensity: 0.8 }).hillshadeLayer.paint?.["hillshade-exaggeration"]
    ).toBe(0.8);
  });

  it("clamps the intensity to the range the UI slider offers", () => {
    expect(buildReliefSpec({ intensity: 5 }).hillshadeLayer.paint?.["hillshade-exaggeration"]).toBe(
      1
    );
    expect(
      buildReliefSpec({ intensity: -1 }).hillshadeLayer.paint?.["hillshade-exaggeration"]
    ).toBe(0);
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

  it("leaves the sea to the basemap by fading the tint in above the shoreline", () => {
    // color-relief paints the whole DEM, ocean included, and in OpenFreeMap `liberty` the
    // relief lands above the `water` layer — an opaque 0 m stop turns the Pacific green.
    const ramp = buildReliefSpec().colorReliefLayer.paint?.["color-relief-color"] as unknown[];
    const seaLevelColour = ramp[4];
    expect(ramp[3]).toBe(0);
    expect(seaLevelColour).toMatch(/rgba\([^)]*,\s*0\s*\)$/);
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
  // The first layers of the real OpenFreeMap `liberty` style, in order, captured from
  // https://tiles.openfreemap.org/styles/liberty on 2026-12-04. `liberty` is the basemap the
  // app loads, so the insertion point is asserted against what ships, not a plausible-looking
  // list: the ids differ from the `dark` style's and relief lands in a different place.
  const libertyLayers = [
    "background",
    "natural_earth",
    "park",
    "park_outline",
    "landuse_residential",
    "landcover_wood",
    "landcover_grass",
    "landcover_ice",
    "landcover_wetland",
    "waterway_tunnel",
    "waterway_river",
    "water",
    "landcover_sand",
    "aeroway_fill",
    "aeroway_runway",
    "tunnel_motorway_link_casing",
    "highway_motorway",
    "building",
    "label_country",
  ];

  it("puts relief over the landcover of the real liberty style but under its roads", () => {
    const before = resolveInsertBefore(libertyLayers);
    expect(before).toBe("aeroway_fill");
    // Shading the parks and woods is the point; roads, buildings and labels stay sharp above.
    expect(libertyLayers.indexOf(before!)).toBeGreaterThan(libertyLayers.indexOf("landcover_wood"));
    expect(libertyLayers.indexOf(before!)).toBeLessThan(libertyLayers.indexOf("highway_motorway"));
  });

  it("puts relief under the buildings, roads and labels of a style with no aeroways", () => {
    expect(
      resolveInsertBefore(["background", "water", "landcover_wood", "building", "label_country"])
    ).toBe("building");
  });

  it("falls back to the first road layer when a style has no buildings", () => {
    expect(resolveInsertBefore(["background", "water", "highway_minor", "label_country"])).toBe(
      "highway_minor"
    );
  });

  it("returns undefined for a style with nothing to sit under, so relief goes on top", () => {
    expect(resolveInsertBefore(["background", "water"])).toBeUndefined();
    expect(resolveInsertBefore([])).toBeUndefined();
  });
});
