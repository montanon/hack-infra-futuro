/**
 * The consulta's result on the map (HIF-150): markers at each similar's real coordinates styled
 * by expediente coverage, connector lines back to the consulted point, one automatic frame for
 * the whole set, replacement — never accumulation — on re-run, and nothing drawn for an empty
 * result. Split out of SimilaresConsulta.test.tsx under the megafile limit.
 *
 * The result is drawn by a deck.gl overlay, on the same plane as the inventory points, so a
 * similar's ring sits on its project's point (HIF-188).
 */
import { act } from "react";
import { fireEvent, render, screen } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import type { SimilaresQuery, SimilaresResult } from "@/api/client";
import {
  FIT_OPTIONS,
  SIMILARES_LINES_LAYER_ID,
  SIMILARES_MARKERS_LAYER_ID,
} from "@/map/similaresLayers";
import { FakeMap, FakeMapLibreOverlay, FakeMarker, instances } from "@/test/fakeMaplibre";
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
// deck.gl's overlay needs WebGL; the fake keeps the layers it is handed.
vi.mock("@deck.gl/maplibre", async () => {
  const fake = await import("@/test/fakeMaplibre");
  return { MapLibreOverlay: fake.FakeMapLibreOverlay };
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

interface DrawnLayer {
  id: string;
  data: unknown[];
  [prop: string]: unknown;
}

/** The overlays the consulta put on the map; at most one at a time. */
function overlaysOn(map: FakeMap): FakeMapLibreOverlay[] {
  return map.controls.filter((c) => c instanceof FakeMapLibreOverlay);
}

function drawnLayer(map: FakeMap, id: string): DrawnLayer {
  const [overlay] = overlaysOn(map);
  if (overlay === undefined) throw new Error("no deck.gl overlay on the map");
  const layer = overlay.layers.find((l) => (l as { id: string }).id === id) as
    | { props: DrawnLayer }
    | undefined;
  if (layer === undefined) throw new Error(`layer ${id} was never drawn`);
  return layer.props;
}

type Accessor = (d: unknown, info: { index: number }) => unknown;

function evaluate(layer: DrawnLayer, name: string): unknown[] {
  const value = layer[name];
  return layer.data.map((d, index) =>
    typeof value === "function" ? (value as Accessor)(d, { index }) : value
  );
}

describe("SimilaresConsulta on the map", () => {
  beforeEach(() => {
    instances.length = 0;
    FakeMarker.instances.length = 0;
    FakeMapLibreOverlay.instances.length = 0;
  });

  it("draws each similar at its real coordinates and a line back to the consulted point", async () => {
    const load = vi.fn<Load>(() => Promise.resolve(fullReport()));
    const map = makeMap();
    renderConsulta(map, load);
    consultar(map, -70.9, -33.1);
    await screen.findByText("Informe de proyectos similares");

    const markers = drawnLayer(map, SIMILARES_MARKERS_LAYER_ID);
    expect(evaluate(markers, "getPosition")).toEqual([
      [-70.7, -33.5],
      [-71.1, -34.2],
    ]);
    expect(markers.data).toMatchObject([
      { id_expediente: "2161802015", coverage: "full" },
      { id_expediente: "9999999999", coverage: "sin_expediente" },
    ]);

    const lines = drawnLayer(map, SIMILARES_LINES_LAYER_ID);
    expect(evaluate(lines, "getSourcePosition")[0]).toEqual([-70.9, -33.1, 0]);
    expect(evaluate(lines, "getTargetPosition")[0]).toEqual([-70.7, -33.5]);
    // Never MapLibre layers: those drape on the terrain and drift off the inventory points.
    expect(map.addedLayers).toEqual([]);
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

    const markers = drawnLayer(map, SIMILARES_MARKERS_LAYER_ID);
    const [fullColor, mutedColor] = evaluate(markers, "getLineColor");
    expect(fullColor).not.toEqual(mutedColor);
    const [fullWidth, mutedWidth] = evaluate(markers, "getLineWidth") as number[];
    expect(fullWidth).toBeGreaterThan(mutedWidth ?? Infinity);
  });

  it("replaces the previous result on a re-run instead of accumulating markers", async () => {
    const load = vi.fn<Load>(() => Promise.resolve(fullReport()));
    const map = makeMap();
    renderConsulta(map, load);
    consultar(map, -70.9, -33.1);
    await screen.findByText("Informe de proyectos similares");
    consultar(map, -71.5, -35.2);
    await screen.findByTestId("punto-consulta");

    // One overlay ever, its layers rewritten: still exactly two markers, not four.
    expect(FakeMapLibreOverlay.instances).toHaveLength(1);
    expect(drawnLayer(map, SIMILARES_MARKERS_LAYER_ID).data).toHaveLength(2);
    expect(drawnLayer(map, SIMILARES_LINES_LAYER_ID).data).toHaveLength(2);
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

    expect(overlaysOn(map)).toEqual([]);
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
    expect(drawnLayer(map, SIMILARES_MARKERS_LAYER_ID).data).toHaveLength(2);

    consultar(map, -71.5, -35.2);
    await act(async () => Promise.resolve());

    expect(drawnLayer(map, SIMILARES_MARKERS_LAYER_ID).data).toHaveLength(0);
    expect(map.fitBoundsCalls).toHaveLength(1);
  });

  it("clears the markers, the lines, the point and the panel when the consulta is cleared", async () => {
    const load = vi.fn<Load>(() => Promise.resolve(fullReport()));
    const map = makeMap();
    renderConsulta(map, load);
    consultar(map, -70.9, -33.1);
    await screen.findByText("Informe de proyectos similares");

    fireEvent.click(screen.getByRole("button", { name: "Limpiar consulta" }));

    expect(overlaysOn(map)).toEqual([]);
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
    expect(drawnLayer(map, SIMILARES_MARKERS_LAYER_ID).data).toHaveLength(2);

    consultar(map, -71.5, -35.2);
    await screen.findByRole("alert");

    expect(overlaysOn(map)).toEqual([]);
  });

  it("removes the result overlay when it unmounts", async () => {
    const load = vi.fn<Load>(() => Promise.resolve(fullReport()));
    const map = makeMap();
    const { unmount } = renderConsulta(map, load);
    consultar(map, -70.9, -33.1);
    await screen.findByText("Informe de proyectos similares");

    unmount();
    expect(overlaysOn(map)).toEqual([]);
  });
});
