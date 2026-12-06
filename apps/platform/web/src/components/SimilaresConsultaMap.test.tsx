/**
 * The consulta's result on the map (HIF-150): markers at each similar's real coordinates styled
 * by expediente coverage, connector lines back to the consulted point, one automatic frame for
 * the whole set, replacement — never accumulation — on re-run, and nothing drawn for an empty
 * result. Split out of SimilaresConsulta.test.tsx under the megafile limit.
 */
import { act } from "react";
import { fireEvent, render, screen } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import type { SimilaresQuery, SimilaresResult } from "@/api/client";
import {
  FIT_OPTIONS,
  SIMILARES_LINES_LAYER_ID,
  SIMILARES_MARKERS_LAYER_ID,
  SIMILARES_SOURCE_ID,
} from "@/map/similaresLayers";
import { FakeGeoJSONSource, FakeMap, FakeMarker, instances } from "@/test/fakeMaplibre";
import { emptyReport, fullReport } from "@/test/similaresFixtures";

import { SimilaresConsulta } from "./SimilaresConsulta";

// `vi.mock` is hoisted above the imports, so the fake is pulled in from inside the factory
// rather than referenced from module scope.
vi.mock("maplibre-gl", async () => {
  const fake = await import("@/test/fakeMaplibre");
  return {
    Map: fake.FakeMap,
    LngLat: fake.FakeLngLat,
    NavigationControl: fake.FakeNavigationControl,
    Marker: fake.FakeMarker,
    setWorkerUrl: vi.fn(),
  };
});

type Load = (q: SimilaresQuery) => Promise<SimilaresResult>;

/** The map view's already-built map: the consulta attaches to it, it never builds its own. */
function makeMap(): FakeMap {
  return new FakeMap({});
}

/** `as never` hands the structural fake to the maplibre-typed prop — never a real map in tests. */
function renderConsulta(map: FakeMap, load: Load) {
  return render(<SimilaresConsulta map={map as never} load={load} />);
}

function dblclick(map: FakeMap, lng: number, lat: number) {
  act(() => {
    map.emit("dblclick", { lngLat: { lng, lat } });
  });
}

/** Chooses a tipología the way a user does: open the combobox, click the option. */
function chooseTipologia() {
  fireEvent.click(screen.getByRole("combobox", { name: "Tipología" }));
  fireEvent.click(screen.getByRole("option", { name: /x\.1 — Centro de almacenamiento de datos/ }));
}

/** The gesture flow: a double-click opens the selector, and choosing in it fires the consulta. */
function consultar(map: FakeMap, lng: number, lat: number) {
  dblclick(map, lng, lat);
  chooseTipologia();
}

interface PaintedLayer {
  id: string;
  paint?: Record<string, unknown>;
}

function drawnSource(map: FakeMap): FakeGeoJSONSource {
  return map.getSource(SIMILARES_SOURCE_ID) as FakeGeoJSONSource;
}

function drawnFeatures(map: FakeMap, kind: "marker" | "line") {
  const fc = drawnSource(map).data as {
    features: { geometry: { type: string }; properties: { kind: string } }[];
  };
  return fc.features.filter((f) => f.properties.kind === kind);
}

function paintedLayer(map: FakeMap, id: string): PaintedLayer {
  const entry = map.addedLayers.find((e) => e.layer.id === id);
  if (entry === undefined) throw new Error(`layer ${id} was never added`);
  return entry.layer;
}

describe("SimilaresConsulta on the map", () => {
  beforeEach(() => {
    instances.length = 0;
    FakeMarker.instances.length = 0;
    FakeGeoJSONSource.instances.length = 0;
  });

  it("draws each similar at its real coordinates and a line back to the consulted point", async () => {
    const load = vi.fn<Load>(() => Promise.resolve(fullReport()));
    const map = makeMap();
    renderConsulta(map, load);
    consultar(map, -70.9, -33.1);
    await screen.findByText("Informe de proyectos similares");

    const markers = drawnFeatures(map, "marker") as unknown as {
      geometry: { coordinates: [number, number] };
      properties: Record<string, unknown>;
    }[];
    expect(markers.map((m) => m.geometry.coordinates)).toEqual([
      [-70.7, -33.5],
      [-71.1, -34.2],
    ]);
    expect(markers[0]?.properties).toMatchObject({ id_expediente: "2161802015", coverage: "full" });
    expect(markers[1]?.properties).toMatchObject({
      id_expediente: "9999999999",
      coverage: "sin_expediente",
    });

    const lines = drawnFeatures(map, "line") as unknown as {
      geometry: { coordinates: [number, number][] };
    }[];
    expect(lines[0]?.geometry.coordinates).toEqual([
      [-70.9, -33.1],
      [-70.7, -33.5],
    ]);
    expect(map.getLayer(SIMILARES_LINES_LAYER_ID)).toBeDefined();
    expect(map.getLayer(SIMILARES_MARKERS_LAYER_ID)).toBeDefined();
  });

  it("frames the consulted point and every similar, with padding and no hard cut", async () => {
    const load = vi.fn<Load>(() => Promise.resolve(fullReport()));
    const map = makeMap();
    renderConsulta(map, load);
    consultar(map, -70.9, -33.1);
    await screen.findByText("Informe de proyectos similares");

    expect(map.fitBoundsCalls).toHaveLength(1);
    const call = map.fitBoundsCalls[0];
    expect(call?.bounds).toEqual([
      [-71.1, -34.2],
      [-70.7, -33.1],
    ]);
    expect(call?.options).toEqual(FIT_OPTIONS);
  });

  it("styles full coverage as highlighted and sin_expediente as muted", async () => {
    const load = vi.fn<Load>(() => Promise.resolve(fullReport()));
    const map = makeMap();
    renderConsulta(map, load);
    consultar(map, -70.9, -33.1);
    await screen.findByText("Informe de proyectos similares");

    const markers = paintedLayer(map, SIMILARES_MARKERS_LAYER_ID);
    const color = markers.paint?.["circle-color"] as unknown[];
    const opacity = markers.paint?.["circle-opacity"] as unknown[];
    // A match on the coverage property: full and sin_expediente get different ink.
    expect(color[0]).toBe("match");
    expect(color[1]).toEqual(["get", "coverage"]);
    expect(color).toContain("full");
    expect(color).toContain("sin_expediente");
    const fullColor = color[color.indexOf("full") + 1];
    const mutedColor = color[color.indexOf("sin_expediente") + 1];
    expect(fullColor).not.toEqual(mutedColor);
    expect(opacity[opacity.indexOf("full") + 1]).toBeGreaterThan(
      opacity[opacity.indexOf("sin_expediente") + 1] as number
    );
  });

  it("replaces the previous result on a re-run instead of accumulating markers", async () => {
    const load = vi.fn<Load>(() => Promise.resolve(fullReport()));
    const map = makeMap();
    renderConsulta(map, load);
    consultar(map, -70.9, -33.1);
    await screen.findByText("Informe de proyectos similares");
    consultar(map, -71.5, -35.2);
    await screen.findByTestId("punto-consulta");

    // One source ever, rewritten through setData: still exactly two markers, not four.
    expect(FakeGeoJSONSource.instances).toHaveLength(1);
    expect(drawnSource(map).setDataCalls).toHaveLength(1);
    expect(drawnFeatures(map, "marker")).toHaveLength(2);
    expect(drawnFeatures(map, "line")).toHaveLength(2);
    expect(map.fitBoundsCalls).toHaveLength(2);
    expect(map.fitBoundsCalls[1]?.bounds).toEqual([
      [-71.5, -35.2],
      [-70.7, -33.5],
    ]);
  });

  it("draws nothing and forces no frame when the result is empty", async () => {
    const load = () => Promise.resolve(emptyReport());
    const map = makeMap();
    renderConsulta(map, load);
    consultar(map, -70.9, -33.1);
    await screen.findByText("Informe de proyectos similares");

    expect(map.getSource(SIMILARES_SOURCE_ID)).toBeUndefined();
    expect(map.fitBoundsCalls).toHaveLength(0);
    // The coverage story still shows in the panel, as today.
    expect(
      screen.getByRole("complementary", { name: "Cobertura del resultado" })
    ).toHaveTextContent("no comparable project in the inventory");
  });

  it("empties the map when a re-run comes back empty, without forcing a frame", async () => {
    const load = vi.fn<Load>((q) =>
      Promise.resolve(q.lon === -70.9 ? fullReport() : emptyReport())
    );
    const map = makeMap();
    renderConsulta(map, load);
    consultar(map, -70.9, -33.1);
    await screen.findByText("Informe de proyectos similares");
    expect(drawnFeatures(map, "marker")).toHaveLength(2);

    consultar(map, -71.5, -35.2);
    await act(async () => Promise.resolve());

    expect(drawnFeatures(map, "marker")).toHaveLength(0);
    expect(map.fitBoundsCalls).toHaveLength(1);
  });

  it("clears the markers, the lines, the point and the panel when the consulta is cleared", async () => {
    const load = vi.fn<Load>(() => Promise.resolve(fullReport()));
    const map = makeMap();
    renderConsulta(map, load);
    consultar(map, -70.9, -33.1);
    await screen.findByText("Informe de proyectos similares");

    fireEvent.click(screen.getByRole("button", { name: "Limpiar consulta" }));

    expect(map.removedLayers).toEqual([SIMILARES_MARKERS_LAYER_ID, SIMILARES_LINES_LAYER_ID]);
    expect(map.removedSources).toEqual([SIMILARES_SOURCE_ID]);
    expect(FakeMarker.instances[0]?.removed).toBe(true);
    expect(screen.queryByText("Informe de proyectos similares")).not.toBeInTheDocument();
    expect(screen.queryByTestId("punto-consulta")).not.toBeInTheDocument();
  });

  it("clears the previous result from the map when the re-run fails", async () => {
    const load = vi.fn<Load>((q) =>
      q.lon === -70.9 ? Promise.resolve(fullReport()) : Promise.reject(new Error("falló"))
    );
    const map = makeMap();
    renderConsulta(map, load);
    consultar(map, -70.9, -33.1);
    await screen.findByText("Informe de proyectos similares");
    expect(drawnFeatures(map, "marker")).toHaveLength(2);

    consultar(map, -71.5, -35.2);
    await screen.findByRole("alert");

    expect(map.removedSources).toEqual([SIMILARES_SOURCE_ID]);
  });

  it("removes the result layers and source when it unmounts", async () => {
    const load = vi.fn<Load>(() => Promise.resolve(fullReport()));
    const map = makeMap();
    const { unmount } = renderConsulta(map, load);
    consultar(map, -70.9, -33.1);
    await screen.findByText("Informe de proyectos similares");

    unmount();
    expect(map.removedLayers).toEqual([SIMILARES_MARKERS_LAYER_ID, SIMILARES_LINES_LAYER_ID]);
    expect(map.removedSources).toEqual([SIMILARES_SOURCE_ID]);
  });
});
