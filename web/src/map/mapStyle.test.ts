import { describe, expect, it } from "vitest";

import {
  buildChileMapStyle,
  CHILE_BOUNDS,
  CHILE_FLY_WAYPOINTS,
  INITIAL_PITCH,
  MAPTERHORN_TILEJSON_URL,
  TERRAIN_SOURCE_ID,
} from "@/map/mapStyle";

describe("buildChileMapStyle", () => {
  it("uses a keyless OpenFreeMap basemap style URL", () => {
    const spec = buildChileMapStyle();
    expect(spec.basemapUrl).toBe("https://tiles.openfreemap.org/styles/liberty");
  });

  it("switches to the dark basemap on request", () => {
    const spec = buildChileMapStyle({ basemap: "dark" });
    expect(spec.basemapUrl).toBe("https://tiles.openfreemap.org/styles/dark");
  });

  it("points the terrain source at the Mapterhorn raster-dem TileJSON", () => {
    const spec = buildChileMapStyle();
    expect(spec.terrainSource.type).toBe("raster-dem");
    expect(spec.terrainSource.url).toBe(MAPTERHORN_TILEJSON_URL);
    expect(spec.terrainSource.url).toContain("mapterhorn.com");
  });

  it("wires setTerrain to the same source id with a default exaggeration", () => {
    const spec = buildChileMapStyle();
    expect(spec.terrain.source).toBe(TERRAIN_SOURCE_ID);
    expect(spec.terrainSourceId).toBe(TERRAIN_SOURCE_ID);
    expect(spec.terrain.exaggeration).toBeGreaterThan(0);
  });

  it("honours a custom exaggeration", () => {
    const spec = buildChileMapStyle({ exaggeration: 2.5 });
    expect(spec.terrain.exaggeration).toBe(2.5);
  });

  it("carries a sky spec for map.setSky", () => {
    const spec = buildChileMapStyle();
    expect(spec.sky["sky-color"]).toBeTruthy();
    expect(spec.sky["horizon-color"]).toBeTruthy();
    expect(spec.sky["atmosphere-blend"]).toBeTruthy();
  });

  it("defaults to the globe projection and can opt into mercator", () => {
    expect(buildChileMapStyle().projection.type).toBe("globe");
    expect(buildChileMapStyle({ projection: "mercator" }).projection.type).toBe("mercator");
  });

  it("fits the initial camera to Chile at a moderate pitch", () => {
    const spec = buildChileMapStyle();
    expect(spec.bounds).toBe(CHILE_BOUNDS);
    expect(spec.pitch).toBeGreaterThanOrEqual(30);
    expect(spec.pitch).toBeLessThanOrEqual(60);
    expect(spec.pitch).toBe(INITIAL_PITCH);
    expect(spec.maxPitch).toBeGreaterThanOrEqual(spec.pitch);
  });

  it("defines the scripted flight through at least three waypoints", () => {
    const spec = buildChileMapStyle();
    expect(spec.flyWaypoints.length).toBeGreaterThanOrEqual(3);
    expect(spec.flyWaypoints).toBe(CHILE_FLY_WAYPOINTS);
    for (const waypoint of spec.flyWaypoints) {
      const [lon, lat] = waypoint.center;
      expect(lon).toBeGreaterThan(-76);
      expect(lon).toBeLessThan(-66);
      expect(lat).toBeGreaterThan(-56);
      expect(lat).toBeLessThan(-17);
    }
  });

  it("uses no API key or token anywhere in the spec", () => {
    const spec = buildChileMapStyle();
    expect(JSON.stringify(spec)).not.toMatch(/key=|token=|apikey/i);
  });
});
