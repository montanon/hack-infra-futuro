import { act } from "react";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { ChileMap } from "@/components/ChileMap";
import { CHILE_FLY_WAYPOINTS, INITIAL_PITCH, MIN_ZOOM, TERRAIN_SOURCE_ID } from "@/map/mapStyle";
import { COLOR_RELIEF_LAYER_ID, HILLSHADE_LAYER_ID, HILLSHADE_SOURCE_ID } from "@/map/relief";

type Handler = (event: unknown) => void;

interface FakeFlyToOptions {
  center: [number, number];
  zoom: number;
  pitch: number;
}

// jsdom has no WebGL: the tests drive a fake Map and assert on the component's
// states and calls, never on rendered tiles. The fake resolves `moveend`
// synchronously, which keeps the scripted tour fast and deterministic.
const { FakeMap, FakeLngLat, FakeNavigationControl, instances } = vi.hoisted(() => {
  class FakeMap {
    static instances: FakeMap[] = [];
    /** When set, the next construction throws this error (e.g. no WebGL). */
    static failWith: Error | null = null;

    /** Layer ids the loaded basemap style reports, in order. */
    static styleLayerIds: string[] = ["background", "water", "building", "label_country"];

    readonly options: Record<string, unknown>;
    private handlers = new Map<string, Handler[]>();
    removed = false;
    sources = new Map<string, unknown>();
    addedLayers: { layer: { id: string }; before: string | undefined }[] = [];
    layoutCalls: { id: string; name: string; value: unknown }[] = [];
    paintCalls: { id: string; name: string; value: unknown }[] = [];
    terrain: unknown;
    sky: unknown;
    projection: unknown;
    callOrder: string[] = [];
    flyToCalls: FakeFlyToOptions[] = [];

    constructor(options: Record<string, unknown>) {
      const err = FakeMap.failWith;
      FakeMap.failWith = null;
      if (err) throw err;
      this.options = options;
      FakeMap.instances.push(this);
    }

    on(type: string, handler: Handler): this {
      const list = this.handlers.get(type) ?? [];
      list.push(handler);
      this.handlers.set(type, list);
      return this;
    }

    once(type: string, handler: Handler): this {
      const wrapped: Handler = (event) => {
        this.off(type, wrapped);
        handler(event);
      };
      return this.on(type, wrapped);
    }

    off(type: string, handler: Handler): this {
      const list = this.handlers.get(type) ?? [];
      this.handlers.set(
        type,
        list.filter((h) => h !== handler)
      );
      return this;
    }

    controls: unknown[] = [];

    addControl(control: unknown): this {
      this.controls.push(control);
      return this;
    }

    addSource(id: string, source: unknown): this {
      this.sources.set(id, source);
      this.callOrder.push("addSource");
      return this;
    }

    addLayer(layer: { id: string }, before?: string): this {
      this.addedLayers.push({ layer, before });
      return this;
    }

    getStyle(): { layers: { id: string }[] } {
      return { layers: FakeMap.styleLayerIds.map((id) => ({ id })) };
    }

    setLayoutProperty(id: string, name: string, value: unknown): this {
      this.layoutCalls.push({ id, name, value });
      return this;
    }

    setPaintProperty(id: string, name: string, value: unknown): this {
      this.paintCalls.push({ id, name, value });
      return this;
    }

    /** Camera the fake reports back; the readout reads it after every `move`. */
    camera = { lng: -70.6693, lat: -33.4489, zoom: 6.2345, pitch: 45.4, bearing: 12.6 };

    getCenter(): { lng: number; lat: number } {
      return { lng: this.camera.lng, lat: this.camera.lat };
    }

    getZoom(): number {
      return this.camera.zoom;
    }

    getPitch(): number {
      return this.camera.pitch;
    }

    getBearing(): number {
      return this.camera.bearing;
    }

    setTerrain(terrain: unknown): this {
      this.terrain = terrain;
      return this;
    }

    setSky(sky: unknown): this {
      this.sky = sky;
      return this;
    }

    setProjection(projection: unknown): this {
      this.projection = projection;
      return this;
    }

    fitBounds(): this {
      this.callOrder.push("fitBounds");
      this.emit("moveend");
      return this;
    }

    flyTo(options: FakeFlyToOptions): this {
      this.callOrder.push("flyTo");
      this.flyToCalls.push(options);
      this.emit("moveend");
      return this;
    }

    remove(): void {
      this.removed = true;
    }

    emit(type: string, event?: unknown): void {
      for (const handler of [...(this.handlers.get(type) ?? [])]) handler(event);
    }
  }

  class FakeLngLat {
    constructor(
      readonly lng: number,
      readonly lat: number
    ) {}
  }

  class FakeNavigationControl {
    constructor(readonly options: Record<string, unknown>) {}
  }

  return { FakeMap, FakeLngLat, FakeNavigationControl, instances: FakeMap.instances };
});

vi.mock("maplibre-gl", () => ({
  Map: FakeMap,
  LngLat: FakeLngLat,
  NavigationControl: FakeNavigationControl,
  setWorkerUrl: vi.fn(),
}));

function lastMap(): InstanceType<typeof FakeMap> {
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
    expect(screen.getByRole("status")).toHaveTextContent("Loading map");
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

  it("offers a draggable compass, since right-drag to tilt and rotate is invisible", () => {
    render(<ChileMap />);
    const control = lastMap().controls.at(-1) as { options: Record<string, unknown> } | undefined;

    expect(control).toBeInstanceOf(FakeNavigationControl);
    // Without `visualizePitch` the compass rotates but does not tilt.
    expect(control?.options).toMatchObject({ visualizePitch: true, showCompass: true });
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
    expect(screen.getByRole("button", { name: "Fly Chile" })).toBeInTheDocument();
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
    expect(map.addedLayers.map((entry) => entry.layer.id)).toEqual([
      COLOR_RELIEF_LAYER_ID,
      HILLSHADE_LAYER_ID,
    ]);
    expect(map.addedLayers.every((entry) => entry.before === "building")).toBe(true);
  });

  it("hides and restores the relief layers from the toggle, without rebuilding the map", () => {
    render(<ChileMap />);
    const map = lastMap();
    act(() => {
      map.emit("load");
    });
    const built = instances.length;
    const toggle = screen.getByRole("checkbox", { name: /shaded relief/i });

    fireEvent.click(toggle);
    expect(map.layoutCalls.filter((c) => c.value === "none").map((c) => c.id)).toEqual([
      COLOR_RELIEF_LAYER_ID,
      HILLSHADE_LAYER_ID,
    ]);

    fireEvent.click(toggle);
    expect(map.layoutCalls.at(-1)).toMatchObject({ value: "visible" });
    // Re-styling the live map, not tearing it down and loading every tile again.
    expect(instances.length).toBe(built);
    expect(map.removed).toBe(false);
  });

  it("re-shades through a paint property when the intensity changes", () => {
    render(<ChileMap />);
    const map = lastMap();
    act(() => {
      map.emit("load");
    });

    fireEvent.change(screen.getByRole("slider", { name: /intensity/i }), { target: { value: "0.9" } });

    expect(map.paintCalls.at(-1)).toEqual({
      id: HILLSHADE_LAYER_ID,
      name: "hillshade-exaggeration",
      value: 0.9,
    });
  });

  it("reads the camera back out after a move, so the invisible constrain can be seen", () => {
    render(<ChileMap />);
    const map = lastMap();
    act(() => {
      map.emit("load");
    });

    expect(screen.queryByTestId("camera-readout")).not.toBeInTheDocument();
    act(() => {
      map.emit("move");
    });

    const readout = screen.getByTestId("camera-readout");
    expect(readout).toHaveTextContent("6.23");
    expect(readout).toHaveTextContent("-70.669, -33.449");
    expect(readout).not.toHaveTextContent("clamped");
  });

  it("says so when the constrain is holding the centre against an edge", () => {
    render(<ChileMap />);
    const map = lastMap();
    act(() => {
      map.emit("load");
    });

    // The east edge of CHILE_BOUNDS: dragging further does nothing and the map looks stuck.
    map.camera = { ...map.camera, lng: -66, zoom: MIN_ZOOM };
    act(() => {
      map.emit("move");
    });

    const readout = screen.getByTestId("camera-readout");
    expect(readout).toHaveTextContent("clamped");
    expect(readout).toHaveTextContent("floor");
  });

  it("shows an explicit error when the basemap fails before load", () => {
    render(<ChileMap />);
    act(() => {
      lastMap().emit("error", { error: { message: "HTTP 404 on style" } });
    });

    expect(screen.getByRole("alert")).toHaveTextContent("HTTP 404 on style");
    expect(screen.queryByRole("button", { name: "Fly Chile" })).not.toBeInTheDocument();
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

    expect(screen.getByRole("button", { name: "Fly Chile" })).toBeInTheDocument();
    expect(screen.getByRole("status")).toHaveTextContent("tile 500");
  });

  it("flies fitBounds then each waypoint when Fly Chile is pressed", async () => {
    render(<ChileMap />);
    const map = lastMap();
    act(() => {
      map.emit("load");
    });

    screen.getByRole("button", { name: "Fly Chile" }).click();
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
      expect(screen.getByRole("button", { name: "Fly Chile" })).not.toBeDisabled();
    });
  });

  it("removes the map on unmount", () => {
    const { unmount } = render(<ChileMap />);
    const map = lastMap();
    unmount();
    expect(map.removed).toBe(true);
  });
});
