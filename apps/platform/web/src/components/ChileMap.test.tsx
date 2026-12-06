import { act } from "react";
import { render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { ChileMap } from "@/components/ChileMap";
import { CHILE_FLY_WAYPOINTS, INITIAL_PITCH, MIN_ZOOM, TERRAIN_SOURCE_ID } from "@/map/mapStyle";
import {
  COLOR_RELIEF_LAYER_ID,
  HILLSHADE_LAYER_ID,
  HILLSHADE_SOURCE_ID,
  MAX_INTENSITY,
} from "@/map/relief";

import { FakeMap, FakeNavigationControl, instances } from "@/test/fakeMaplibre";

// `vi.mock` is hoisted above the imports, so the fake is pulled in from inside the factory
// rather than referenced from module scope.
vi.mock("maplibre-gl", async () => {
  const fake = await import("@/test/fakeMaplibre");
  return {
    Map: fake.FakeMap,
    LngLat: fake.FakeLngLat,
    NavigationControl: fake.FakeNavigationControl,
    setWorkerUrl: vi.fn(),
  };
});

function lastMap(): FakeMap {
  const map = instances[instances.length - 1];
  if (!map) throw new Error("expected the component to construct a map");
  return map;
}

describe("ChileMap", () => {
  beforeEach(() => {
    instances.length = 0;
  });

  it("shows a loading state before the map finishes loading", () => {
    render(<ChileMap />);
    expect(screen.getByRole("status")).toHaveTextContent("Cargando mapa");
  });

  it("builds the map on the keyless basemap, fitted to Chile at the initial pitch", () => {
    render(<ChileMap />);
    const map = lastMap();
    expect(map.options.style).toBe("https://tiles.openfreemap.org/styles/liberty");
    expect(map.options.pitch).toBe(INITIAL_PITCH);
    expect(map.options.bounds).toBeDefined();
    expect(map.options.maxPitch).toBe(85);
  });

  it("holds the camera on Chile with a constrain callback and a zoom floor", () => {
    render(<ChileMap />);
    const map = lastMap();

    expect(map.options.minZoom).toBe(MIN_ZOOM);
    // `maxBounds` is ignored on a globe, so the camera has to be held this way instead.
    const constrain = map.options.transformConstrain as (
      lngLat: { lng: number; lat: number },
      zoom: number
    ) => { center: { lng: number; lat: number }; zoom: number };
    expect(constrain).toBeTypeOf("function");
    expect(constrain({ lng: -70.67, lat: -33.45 }, 6)).toMatchObject({
      center: { lng: -70.67, lat: -33.45 },
      zoom: 6,
    });
    // Dragged to Madrid, the centre comes back onto the country's edge.
    const pulled = constrain({ lng: -3.7, lat: 40.4 }, 4);
    expect(pulled.center.lng).toBeLessThanOrEqual(-66);
    expect(pulled.center.lng).toBeGreaterThanOrEqual(-76);
    expect(pulled.center.lat).toBeLessThanOrEqual(-17);
    expect(pulled.center.lat).toBeGreaterThanOrEqual(-56);
  });

  it("adds no zoom or compass control, which would cover the top-right corner", () => {
    render(<ChileMap />);

    expect(lastMap().controls.some((c) => c instanceof FakeNavigationControl)).toBe(false);
  });

  it("applies terrain, sky and the globe projection, then calls onMapReady", () => {
    const onMapReady = vi.fn<(map: unknown) => void>();
    render(<ChileMap onMapReady={onMapReady} />);
    const map = lastMap();
    act(() => {
      map.emit("load");
    });

    expect(map.sources.get(TERRAIN_SOURCE_ID)).toMatchObject({ type: "raster-dem" });
    expect(map.terrain).toMatchObject({ source: TERRAIN_SOURCE_ID });
    expect(map.sky).toBeTruthy();
    expect(map.projection).toEqual({ type: "globe" });
    expect(onMapReady).toHaveBeenCalledWith(map);
    expect(screen.getByRole("button", { name: "Volar por Chile" })).toBeInTheDocument();
  });

  it("is ready on style.load, without waiting for the tiles, and only sets up once", () => {
    const onMapReady = vi.fn<(map: unknown) => void>();
    render(<ChileMap onMapReady={onMapReady} />);
    const map = lastMap();
    act(() => {
      map.emit("style.load");
      map.emit("load");
    });

    expect(onMapReady).toHaveBeenCalledTimes(1);
    expect(screen.getByRole("button", { name: "Volar por Chile" })).toBeInTheDocument();
  });

  it("caps the DEM zoom and trims the render work", () => {
    render(<ChileMap />);
    const map = lastMap();
    act(() => {
      map.emit("load");
    });

    expect(map.sources.get(TERRAIN_SOURCE_ID)).toMatchObject({ maxzoom: 11 });
    expect(map.sources.get(HILLSHADE_SOURCE_ID)).toMatchObject({ maxzoom: 11 });
    expect(map.options.fadeDuration).toBe(0);
    expect(map.options.refreshExpiredTiles).toBe(false);
    expect(map.options.cancelPendingTileRequestsWhileZooming).toBe(true);
    expect(map.options.pixelRatio).toBeLessThanOrEqual(2);
    expect(map.options.preserveDrawingBuffer).toBeUndefined();
  });

  it("shades the terrain from a DEM source of its own, under the basemap's buildings", () => {
    render(<ChileMap />);
    const map = lastMap();
    act(() => {
      map.emit("load");
    });

    // A shared source makes MapLibre warn and lowers render quality.
    expect(map.sources.get(HILLSHADE_SOURCE_ID)).toMatchObject({ type: "raster-dem" });
    expect(HILLSHADE_SOURCE_ID).not.toBe(TERRAIN_SOURCE_ID);
    // Tint first, shading over it, both under "building".
    const relief = map.addedLayers.filter((entry) =>
      [COLOR_RELIEF_LAYER_ID, HILLSHADE_LAYER_ID].includes(entry.layer.id)
    );
    expect(relief.map((entry) => entry.layer.id)).toEqual([
      COLOR_RELIEF_LAYER_ID,
      HILLSHADE_LAYER_ID,
    ]);
    expect(relief.every((entry) => entry.before === "building")).toBe(true);
  });

  it("keeps the shaded relief always on at maximum intensity, with no controls", () => {
    render(<ChileMap />);
    const map = lastMap();
    act(() => {
      map.emit("load");
    });

    // Fixed configuration, not user state: there is nothing to toggle or slide.
    expect(screen.queryByRole("checkbox")).not.toBeInTheDocument();
    expect(screen.queryByRole("slider")).not.toBeInTheDocument();
    expect(
      map.layoutCalls.filter((c) => [COLOR_RELIEF_LAYER_ID, HILLSHADE_LAYER_ID].includes(c.id))
    ).toEqual([
      { id: COLOR_RELIEF_LAYER_ID, name: "visibility", value: "visible" },
      { id: HILLSHADE_LAYER_ID, name: "visibility", value: "visible" },
    ]);
    expect(map.paintCalls).toContainEqual({
      id: HILLSHADE_LAYER_ID,
      name: "hillshade-exaggeration",
      value: MAX_INTENSITY,
    });
    // Re-styling the live map, not tearing it down and loading every tile again.
    expect(instances.length).toBe(1);
    expect(map.removed).toBe(false);
  });

  it("never shows a debug camera readout, even after the camera moves", async () => {
    render(<ChileMap />);
    const map = lastMap();
    act(() => {
      map.emit("load");
    });
    act(() => {
      map.emit("move");
    });
    // A frame for any coalesced listener to fire: the readout used to land on the next one.
    await act(
      () =>
        new Promise<void>((resolve) =>
          requestAnimationFrame(() => {
            resolve();
          })
        )
    );
    expect(screen.queryByTestId("camera-readout")).not.toBeInTheDocument();
  });

  it("shows an explicit error when the basemap fails before load", () => {
    render(<ChileMap />);
    act(() => {
      lastMap().emit("error", { error: { message: "HTTP 404 on style" } });
    });

    expect(screen.getByRole("alert")).toHaveTextContent("HTTP 404 on style");
    expect(screen.queryByRole("button", { name: "Volar por Chile" })).not.toBeInTheDocument();
  });

  it("shows an explicit error when the map cannot start at all", async () => {
    FakeMap.failWith = new Error("WebGL2 is required");
    render(<ChileMap />);
    // Construction errors are reported on a microtask, not synchronously.
    expect(await screen.findByRole("alert")).toHaveTextContent("WebGL2 is required");
  });

  it("reports a post-load tile error as degraded, not as a blank map", () => {
    render(<ChileMap />);
    const map = lastMap();
    act(() => {
      map.emit("load");
    });
    act(() => {
      map.emit("error", { error: { message: "tile 500" } });
    });

    expect(screen.getByRole("button", { name: "Volar por Chile" })).toBeInTheDocument();
    expect(screen.getByRole("status")).toHaveTextContent("tile 500");
  });

  it("flies fitBounds then each waypoint when Volar por Chile is pressed", async () => {
    render(<ChileMap />);
    const map = lastMap();
    act(() => {
      map.emit("load");
    });

    screen.getByRole("button", { name: "Volar por Chile" }).click();
    await waitFor(() => {
      expect(map.flyToCalls).toHaveLength(CHILE_FLY_WAYPOINTS.length);
    });

    expect(map.callOrder.filter((c) => c === "fitBounds" || c === "flyTo")).toEqual([
      "fitBounds",
      "flyTo",
      "flyTo",
      "flyTo",
    ]);
    expect(map.flyToCalls.map((call) => call.center)).toEqual(
      CHILE_FLY_WAYPOINTS.map((waypoint) => waypoint.center)
    );
    await waitFor(() => {
      expect(screen.getByRole("button", { name: "Volar por Chile" })).not.toBeDisabled();
    });
  });

  it("removes the map on unmount", () => {
    const { unmount } = render(<ChileMap />);
    const map = lastMap();
    unmount();
    expect(map.removed).toBe(true);
  });
});
