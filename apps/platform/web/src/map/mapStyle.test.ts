import { describe, expect, it } from "vitest";

import {
  buildChileMapStyle,
  CHILE_BOUNDS,
  CHILE_FLY_WAYPOINTS,
  constrainCentreToChile,
  INITIAL_PITCH,
  MAPTERHORN_ATTRIBUTION,
  MAPTERHORN_TILES_URL,
  OPENFREEMAP_PLANET_URL,
  basemapPreloads,
  MIN_ZOOM,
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
    // The tiles themselves, not a TileJSON to fetch first: no round trip before the first tile.
    expect(spec.terrainSource.url).toBeUndefined();
    expect(spec.terrainSource.tiles).toEqual([MAPTERHORN_TILES_URL]);
    expect(spec.terrainSource.encoding).toBe("terrarium");
    expect(spec.terrainSource.tileSize).toBe(512);
    expect(spec.terrainSource.attribution).toBe(MAPTERHORN_ATTRIBUTION);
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

  it("fits the initial camera to Chile at a slight tilt", () => {
    const spec = buildChileMapStyle();
    expect(spec.bounds).toBe(CHILE_BOUNDS);
    // Tilted enough to read as 3D, not so much that the country foreshortens away.
    expect(spec.pitch).toBeGreaterThan(0);
    expect(spec.pitch).toBeLessThanOrEqual(45);
    expect(spec.pitch).toBe(INITIAL_PITCH);
    expect(spec.maxPitch).toBeGreaterThanOrEqual(spec.pitch);
  });

  it("stops the camera pulling back past the whole country", () => {
    expect(buildChileMapStyle().minZoom).toBe(MIN_ZOOM);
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

describe("constrainCentreToChile", () => {
  const [[west, south], [east, north]] = CHILE_BOUNDS as [[number, number], [number, number]];

  it("leaves a centre that is already over Chile untouched", () => {
    expect(constrainCentreToChile(-70.67, -33.45)).toEqual({ lng: -70.67, lat: -33.45 });
  });

  it("pulls a centre dragged off the country back to the nearest edge", () => {
    // Madrid, Antarctica and the mid-Pacific all land back on Chile.
    expect(constrainCentreToChile(-3.7, 40.4)).toEqual({ lng: east, lat: north });
    expect(constrainCentreToChile(0, -80)).toEqual({ lng: east, lat: south });
    expect(constrainCentreToChile(-140, -33.45)).toEqual({ lng: west, lat: -33.45 });
  });

  it("keeps the corners of the bounds reachable", () => {
    expect(constrainCentreToChile(west, south)).toEqual({ lng: west, lat: south });
    expect(constrainCentreToChile(east, north)).toEqual({ lng: east, lat: north });
  });
});

describe("basemapPreloads", () => {
  it("names the style the map opens with, then the vector TileJSON that style reads", () => {
    expect(basemapPreloads()).toEqual([buildChileMapStyle().basemapUrl, OPENFREEMAP_PLANET_URL]);
    expect(basemapPreloads({ basemap: "dark" })[0]).toBe(
      buildChileMapStyle({ basemap: "dark" }).basemapUrl
    );
  });
});
