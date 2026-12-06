import { act } from "react";
import { fireEvent, render, screen } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import type { SimilaresQuery, SimilaresResult } from "@/api/client";
import { FakeMap, FakeMarker, instances } from "@/test/fakeMaplibre";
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
// The similares are drawn by a deck.gl overlay, which needs WebGL; the fake keeps its layers.
vi.mock("@deck.gl/maplibre", async () => {
  const fake = await import("@/test/fakeMaplibre");
  return { MapLibreOverlay: fake.FakeMapLibreOverlay };
});

type Load = (q: SimilaresQuery) => Promise<SimilaresResult>;

/** The map view's already-built map: the consulta attaches to it, it never builds its own. */
function makeMap(): FakeMap {
  return new FakeMap({});
}

/**
 * Renders the consulta on a fake map. `as never` is how the repo hands a structural fake to
 * the maplibre-typed prop (same convention as ProjectOverlay.test) — never a real map in tests.
 */
function renderConsulta(map: FakeMap, load: Load) {
  return render(<SimilaresConsulta map={map as never} load={load} />);
}

function dblclick(map: FakeMap, lng: number, lat: number) {
  act(() => {
    map.emit("dblclick", { lngLat: { lng, lat } });
  });
}

function combobox() {
  return screen.getByRole("combobox", { name: "Tipología" });
}

/** Chooses a tipología the way a user does: open the combobox, click the option. */
function chooseTipologia(match = /x\.1 — Centro de almacenamiento de datos/) {
  fireEvent.click(combobox());
  fireEvent.click(screen.getByRole("option", { name: match }));
}

/**
 * The gesture flow (HIF-169): a double-click opens the selector, and only selecting a
 * tipología in it fires the consulta for that point.
 */
function consultar(map: FakeMap, lng: number, lat: number) {
  dblclick(map, lng, lat);
  chooseTipologia();
}

/**
 * The report as the wire delivers it (HIF-159): rows without a surveyed location carry no
 * `lon`/`lat` keys at all — the API omits them — so at runtime they are `undefined`.
 */
function reportAsTheWireSendsIt(): SimilaresResult {
  return JSON.parse(
    JSON.stringify(fullReport(), (key, value: unknown) =>
      key === "lon" || key === "lat" ? undefined : value
    )
  ) as SimilaresResult;
}

/** A report whose coordinates are finite but impossible: MapLibre rejects the frame. */
function reportWithInvalidLatitude(): SimilaresResult {
  const report = fullReport();
  report.similars = report.similars.map((s) => ({ ...s, lat: 95 }));
  return report;
}

describe("SimilaresConsulta", () => {
  beforeEach(() => {
    instances.length = 0;
    FakeMarker.instances.length = 0;
  });

  it("attaches to the map it is given instead of building one of its own", () => {
    const load = vi.fn<Load>(() => Promise.resolve(fullReport()));
    const map = makeMap();
    renderConsulta(map, load);

    // One construction: the test's own. The consulta adds no second map instance.
    expect(instances).toHaveLength(1);
  });

  it("takes the map's double-click away from zooming, so the gesture means consulta", () => {
    const load = vi.fn<Load>(() => Promise.resolve(fullReport()));
    const map = makeMap();
    renderConsulta(map, load);
    expect(map.doubleClickZoom.disabled).toBe(true);
  });

  it("shows no tipología selector before any double-click: the combobox is not permanent", () => {
    const load = vi.fn<Load>(() => Promise.resolve(fullReport()));
    const map = makeMap();
    renderConsulta(map, load);

    expect(screen.queryByRole("combobox")).not.toBeInTheDocument();
  });

  it("a double-click opens the tipología selector anchored to that point, firing nothing yet", () => {
    const load = vi.fn<Load>(() => Promise.resolve(fullReport()));
    const map = makeMap();
    renderConsulta(map, load);
    dblclick(map, -70.9, -33.1);

    expect(combobox()).toBeInTheDocument();
    expect(screen.getByTestId("punto-consulta")).toHaveTextContent("-33.1000, -70.9000");
    // The gesture alone never consults: only a chosen tipología does.
    expect(load).not.toHaveBeenCalled();
    expect(FakeMarker.instances).toHaveLength(0);
  });

  it("keeps the open selector glued to its point while the map pans and zooms", () => {
    const load = vi.fn<Load>(() => Promise.resolve(fullReport()));
    const map = makeMap();
    renderConsulta(map, load);
    dblclick(map, -70.9, -33.1);

    const picker = screen.getByRole("dialog", { name: "Selector de tipología" });
    const anchored = map.project({ lng: -70.9, lat: -33.1 });
    expect(picker.style.left).toBe(`${String(anchored.x)}px`);
    expect(picker.style.top).toBe(`${String(anchored.y)}px`);

    act(() => {
      map.jumpTo({ center: { lng: -71.2, lat: -33.8 }, zoom: 9 });
    });

    // The card re-projected with the camera: it still sits at its point.
    const moved = map.project({ lng: -70.9, lat: -33.1 });
    expect(picker.style.left).toBe(`${String(moved.x)}px`);
    expect(picker.style.top).toBe(`${String(moved.y)}px`);
    expect(moved).not.toEqual(anchored);
  });

  it("fires the consulta for the double-clicked point once the tipología is chosen", async () => {
    const load = vi.fn<Load>(() => Promise.resolve(fullReport()));
    const map = makeMap();
    renderConsulta(map, load);
    consultar(map, -70.9, -33.1);

    expect(load).toHaveBeenCalledWith({ lon: -70.9, lat: -33.1, letraTipologia: "x.1" });
    expect(await screen.findByText("Proyectos similares")).toBeInTheDocument();
  });

  it("cancelling the selector before choosing leaves no active consulta", () => {
    const load = vi.fn<Load>(() => Promise.resolve(fullReport()));
    const map = makeMap();
    renderConsulta(map, load);
    dblclick(map, -70.9, -33.1);
    fireEvent.click(screen.getByRole("button", { name: "Cancelar consulta" }));

    expect(screen.queryByRole("combobox")).not.toBeInTheDocument();
    expect(load).not.toHaveBeenCalled();
    expect(FakeMarker.instances).toHaveLength(0);
    expect(screen.queryByText("Proyectos similares")).not.toBeInTheDocument();
  });

  it("cancelling after a consulta leaves the map without an active consulta", async () => {
    const load = vi.fn<Load>(() => Promise.resolve(fullReport()));
    const map = makeMap();
    renderConsulta(map, load);
    consultar(map, -70.9, -33.1);
    await screen.findByText("Proyectos similares");

    // A new double-click reopens the selector; cancelling it clears everything.
    dblclick(map, -71.5, -35.2);
    fireEvent.click(screen.getByRole("button", { name: "Cancelar consulta" }));

    expect(screen.queryByText("Proyectos similares")).not.toBeInTheDocument();
    expect(screen.queryByTestId("punto-consulta")).not.toBeInTheDocument();
    expect(FakeMarker.instances[0]?.removed).toBe(true);
  });

  it("reports when the report panel opens and closes (HIF-225)", async () => {
    const load = vi.fn<Load>(() => Promise.resolve(fullReport()));
    const onReportOpenChange = vi.fn();
    const map = makeMap();
    render(
      <SimilaresConsulta map={map as never} load={load} onReportOpenChange={onReportOpenChange} />
    );
    consultar(map, -70.9, -33.1);
    await screen.findByText("Proyectos similares");
    expect(onReportOpenChange).toHaveBeenLastCalledWith(true);

    fireEvent.click(screen.getByRole("button", { name: "Limpiar consulta" }));
    expect(onReportOpenChange).toHaveBeenLastCalledWith(false);
  });

  it("closing the list with Escape keeps the selector open: the point is still being prepared", () => {
    const load = vi.fn<Load>(() => Promise.resolve(fullReport()));
    const map = makeMap();
    renderConsulta(map, load);
    dblclick(map, -70.9, -33.1);

    fireEvent.click(combobox());
    fireEvent.keyDown(combobox(), { key: "Escape" });

    expect(screen.queryByRole("listbox")).not.toBeInTheDocument();
    expect(combobox()).toBeInTheDocument();
    expect(load).not.toHaveBeenCalled();
  });

  it("marks the chosen point visibly, on the map and in words", async () => {
    const load = vi.fn<Load>(() => Promise.resolve(fullReport()));
    const map = makeMap();
    renderConsulta(map, load);
    consultar(map, -70.9, -33.1);
    await screen.findByText("Proyectos similares");

    const marker = FakeMarker.instances[0];
    expect(marker?.lngLat).toEqual({ lng: -70.9, lat: -33.1 });
    expect(marker?.addedTo).toBe(map);
    expect(screen.getByTestId("punto-consulta")).toHaveTextContent("-33.1000, -70.9000");
  });

  it("redoes the consulta from a new double-click, moving the one marker instead of adding", async () => {
    const load = vi.fn<Load>(() => Promise.resolve(fullReport()));
    const map = makeMap();
    renderConsulta(map, load);
    consultar(map, -70.9, -33.1);
    await screen.findByText("Proyectos similares");
    consultar(map, -71.5, -35.2);

    expect(load).toHaveBeenLastCalledWith({ lon: -71.5, lat: -35.2, letraTipologia: "x.1" });
    expect(load).toHaveBeenCalledTimes(2);
    expect(FakeMarker.instances).toHaveLength(1);
    expect(FakeMarker.instances[0]?.lngLat).toEqual({ lng: -71.5, lat: -35.2 });
  });

  it("a double-click alone never fires a consulta: the choice is the trigger", () => {
    const load = vi.fn<Load>(() => Promise.resolve(fullReport()));
    const map = makeMap();
    renderConsulta(map, load);
    dblclick(map, -70.9, -33.1);

    expect(load).not.toHaveBeenCalled();
    // A consulta that never fired marks nothing: the marked point is always the queried one.
    expect(FakeMarker.instances).toHaveLength(0);
  });

  it("never shows a slow earlier response over a newer point's consulta", async () => {
    let resolveFirst: (report: SimilaresResult) => void = () => undefined;
    const load = vi.fn<Load>((q) =>
      q.lon === -70.9
        ? new Promise<SimilaresResult>((res) => {
            resolveFirst = res;
          })
        : Promise.resolve(emptyReport())
    );
    const map = makeMap();
    renderConsulta(map, load);
    consultar(map, -70.9, -33.1);
    consultar(map, -71.5, -35.2);

    // The newer point's fast response wins…
    await screen.findByText("Proyectos similares");
    expect(screen.getByTestId("punto-consulta")).toHaveTextContent("-35.2000, -71.5000");
    expect(
      screen.getByRole("complementary", { name: "Cobertura del resultado" })
    ).toHaveTextContent("no comparable project in the inventory");
    // …and the stale slow response arriving later changes nothing.
    await act(async () => {
      resolveFirst(fullReport());
      await Promise.resolve();
    });
    expect(
      screen.getByRole("complementary", { name: "Cobertura del resultado" })
    ).toHaveTextContent("no comparable project in the inventory");
  });

  it("shows a loading state while the consulta runs", async () => {
    let resolve: (report: SimilaresResult) => void = () => undefined;
    const load = vi.fn<Load>(
      () =>
        new Promise<SimilaresResult>((res) => {
          resolve = res;
        })
    );
    const map = makeMap();
    renderConsulta(map, load);
    consultar(map, -70.9, -33.1);

    expect(screen.getByRole("status")).toHaveTextContent("Cargando informe");
    await act(async () => {
      resolve(fullReport());
      await Promise.resolve();
    });
    expect(screen.queryByRole("status")).not.toBeInTheDocument();
  });

  it("shows an API failure as an error, never as an empty report", async () => {
    const load = () =>
      Promise.reject(new Error("No se pudo cargar el informe de proyectos similares"));
    const map = makeMap();
    renderConsulta(map, load);
    consultar(map, -70.9, -33.1);

    expect(await screen.findByRole("alert")).toHaveTextContent(
      "No se pudo cargar el informe de proyectos similares"
    );
    expect(screen.queryByText("Proyectos similares")).not.toBeInTheDocument();
  });

  it("renders the report when the similars carry no surveyed location, instead of hanging on the spinner (HIF-159)", async () => {
    // Production payload: the API omits the coordinate keys for unsurveyed rows. Before the
    // fix the drawing step turned them into NaN, MapLibre threw `Invalid LngLat object`, and
    // the consulta spun forever with no feedback even though the API had answered 200.
    const load = () => Promise.resolve(reportAsTheWireSendsIt());
    const map = makeMap();
    renderConsulta(map, load);
    consultar(map, -70.9, -33.1);

    expect(await screen.findByText("Proyectos similares")).toBeInTheDocument();
    expect(screen.queryByRole("status")).not.toBeInTheDocument();
    // Nothing could be drawn: no overlay added, no frame forced.
    expect(map.controls).toEqual([]);
    expect(map.fitBoundsCalls).toHaveLength(0);
  });

  it("ends the loading state with a visible error when drawing the result fails — never a spinner forever (HIF-159)", async () => {
    const load = () => Promise.resolve(reportWithInvalidLatitude());
    const map = makeMap();
    renderConsulta(map, load);
    consultar(map, -70.9, -33.1);

    // MapLibre rejects the impossible frame; the consulta must surface that, not spin.
    expect(await screen.findByRole("alert")).toHaveTextContent("Invalid LngLat latitude");
    expect(screen.queryByRole("status")).not.toBeInTheDocument();
    expect(screen.queryByText("Proyectos similares")).not.toBeInTheDocument();
  });

  it("renders an empty result as a report with coverage, not as an error", async () => {
    const load = () => Promise.resolve(emptyReport());
    const map = makeMap();
    renderConsulta(map, load);
    consultar(map, -70.9, -33.1);

    expect(await screen.findByText("Proyectos similares")).toBeInTheDocument();
    expect(
      screen.getByRole("complementary", { name: "Cobertura del resultado" })
    ).toHaveTextContent("no comparable project in the inventory");
  });

  it("offers no coordinate inputs: the map is the input", () => {
    const load = vi.fn<Load>(() => Promise.resolve(fullReport()));
    const map = makeMap();
    renderConsulta(map, load);
    dblclick(map, -70.9, -33.1);

    expect(screen.queryByLabelText("Latitud")).not.toBeInTheDocument();
    expect(screen.queryByLabelText("Longitud")).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Consultar" })).not.toBeInTheDocument();
  });

  it("removes the marker and restores the zoom gesture when it unmounts", async () => {
    const load = vi.fn<Load>(() => Promise.resolve(fullReport()));
    const map = makeMap();
    const { unmount } = renderConsulta(map, load);
    consultar(map, -70.9, -33.1);
    await screen.findByText("Proyectos similares");

    unmount();
    expect(FakeMarker.instances[0]?.removed).toBe(true);
    expect(map.doubleClickZoom.disabled).toBe(false);
  });
});
