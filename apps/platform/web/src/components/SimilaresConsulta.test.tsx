import { act } from "react";
import { fireEvent, render, screen } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import type { SimilaresQuery, SimilaresResult } from "@/api/client";
import { SIMILARES_SOURCE_ID } from "@/map/similaresLayers";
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

  it("fires the consulta for the double-clicked point and the chosen tipología", async () => {
    const load = vi.fn<Load>(() => Promise.resolve(fullReport()));
    const map = makeMap();
    renderConsulta(map, load);
    chooseTipologia();
    dblclick(map, -70.9, -33.1);

    expect(load).toHaveBeenCalledWith({ lon: -70.9, lat: -33.1, letraTipologia: "x.1" });
    expect(await screen.findByText("Informe de proyectos similares")).toBeInTheDocument();
  });

  it("opens the full tipología list on click, before any typing", () => {
    const load = vi.fn<Load>(() => Promise.resolve(fullReport()));
    const map = makeMap();
    renderConsulta(map, load);

    expect(screen.queryByRole("listbox")).not.toBeInTheDocument();
    fireEvent.click(combobox());

    const options = screen.getAllByRole("option");
    // The whole official catalog is offered, not a few suggestions: dozens of entries,
    // each named in natural language with its letter.
    expect(options.length).toBeGreaterThan(50);
    expect(
      screen.getByRole("option", { name: /x\.1 — Centro de almacenamiento de datos/ })
    ).toBeInTheDocument();
    expect(screen.getByRole("option", { name: /e\.1 — Aeropuertos/ })).toBeInTheDocument();
  });

  it("filters the list as the user types, in natural language", () => {
    const load = vi.fn<Load>(() => Promise.resolve(fullReport()));
    const map = makeMap();
    renderConsulta(map, load);

    fireEvent.click(combobox());
    fireEvent.change(combobox(), { target: { value: "almacenamiento" } });

    expect(
      screen.getByRole("option", { name: /x\.1 — Centro de almacenamiento de datos/ })
    ).toBeInTheDocument();
    expect(screen.queryByRole("option", { name: /Aeropuertos/ })).not.toBeInTheDocument();
  });

  it("chooses with the keyboard: arrows move through the list and Enter selects", async () => {
    const load = vi.fn<Load>(() => Promise.resolve(fullReport()));
    const map = makeMap();
    renderConsulta(map, load);

    fireEvent.click(combobox());
    // The first option is pre-highlighted; one ArrowDown moves to the second (a.2).
    fireEvent.keyDown(combobox(), { key: "ArrowDown" });
    fireEvent.keyDown(combobox(), { key: "Enter" });

    expect(combobox()).toHaveValue("a.2 — Drenaje o desecación");
    expect(screen.queryByRole("listbox")).not.toBeInTheDocument();
    dblclick(map, -70.9, -33.1);
    expect(load).toHaveBeenCalledWith({ lon: -70.9, lat: -33.1, letraTipologia: "a.2" });
    expect(await screen.findByText("Informe de proyectos similares")).toBeInTheDocument();
  });

  it("closes the list on Escape without choosing a tipología", () => {
    const load = vi.fn<Load>(() => Promise.resolve(fullReport()));
    const map = makeMap();
    renderConsulta(map, load);

    fireEvent.click(combobox());
    expect(screen.getByRole("listbox")).toBeInTheDocument();
    fireEvent.keyDown(combobox(), { key: "Escape" });

    expect(screen.queryByRole("listbox")).not.toBeInTheDocument();
    // Nothing was chosen: the consulta is still refused.
    dblclick(map, -70.9, -33.1);
    expect(load).not.toHaveBeenCalled();
    expect(screen.getByRole("alert")).toHaveTextContent("tipología");
  });

  it("closes the list when the click lands outside, without choosing a tipología", () => {
    const load = vi.fn<Load>(() => Promise.resolve(fullReport()));
    const map = makeMap();
    renderConsulta(map, load);

    fireEvent.click(combobox());
    expect(screen.getByRole("listbox")).toBeInTheDocument();
    fireEvent.mouseDown(document.body);

    expect(screen.queryByRole("listbox")).not.toBeInTheDocument();
    // Nothing was chosen: the consulta is still refused.
    dblclick(map, -70.9, -33.1);
    expect(load).not.toHaveBeenCalled();
    expect(screen.getByRole("alert")).toHaveTextContent("tipología");
  });

  it("closes the list when focus leaves the combobox, without choosing a tipología", () => {
    const load = vi.fn<Load>(() => Promise.resolve(fullReport()));
    const map = makeMap();
    renderConsulta(map, load);

    fireEvent.click(combobox());
    expect(screen.getByRole("listbox")).toBeInTheDocument();
    fireEvent.blur(combobox(), { relatedTarget: document.body });

    expect(screen.queryByRole("listbox")).not.toBeInTheDocument();
  });

  it("still selects the option the user clicks, even though the click blurs the input", () => {
    const load = vi.fn<Load>(() => Promise.resolve(fullReport()));
    const map = makeMap();
    renderConsulta(map, load);

    fireEvent.click(combobox());
    const option = screen.getByRole("option", { name: /e\.1 — Aeropuertos/ });
    // A real click on an option first presses the mouse (outside-close must spare it) and
    // blurs the input with no focus target — the selection must still land.
    fireEvent.mouseDown(option);
    fireEvent.blur(combobox(), { relatedTarget: null });
    fireEvent.click(option);

    expect(combobox()).toHaveValue("e.1 — Aeropuertos");
    expect(screen.queryByRole("listbox")).not.toBeInTheDocument();
  });

  it("marks the chosen point visibly, on the map and in words", () => {
    const load = vi.fn<Load>(() => Promise.resolve(fullReport()));
    const map = makeMap();
    renderConsulta(map, load);
    chooseTipologia();
    dblclick(map, -70.9, -33.1);

    const marker = FakeMarker.instances[0];
    expect(marker?.lngLat).toEqual({ lng: -70.9, lat: -33.1 });
    expect(marker?.addedTo).toBe(map);
    expect(screen.getByTestId("punto-consulta")).toHaveTextContent("-33.1000, -70.9000");
  });

  it("redoes the consulta on another double-click, moving the one marker instead of adding", async () => {
    const load = vi.fn<Load>(() => Promise.resolve(fullReport()));
    const map = makeMap();
    renderConsulta(map, load);
    chooseTipologia();
    dblclick(map, -70.9, -33.1);
    await screen.findByText("Informe de proyectos similares");
    dblclick(map, -71.5, -35.2);

    expect(load).toHaveBeenLastCalledWith({ lon: -71.5, lat: -35.2, letraTipologia: "x.1" });
    expect(load).toHaveBeenCalledTimes(2);
    expect(FakeMarker.instances).toHaveLength(1);
    expect(FakeMarker.instances[0]?.lngLat).toEqual({ lng: -71.5, lat: -35.2 });
  });

  it("refuses the consulta while no tipología is chosen", () => {
    const load = vi.fn<Load>(() => Promise.resolve(fullReport()));
    const map = makeMap();
    renderConsulta(map, load);
    dblclick(map, -70.9, -33.1);

    expect(load).not.toHaveBeenCalled();
    expect(screen.getByRole("alert")).toHaveTextContent("tipología");
    // A refused consulta marks nothing: the marked point is always the queried one.
    expect(FakeMarker.instances).toHaveLength(0);
    expect(screen.queryByTestId("punto-consulta")).not.toBeInTheDocument();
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
    chooseTipologia();
    dblclick(map, -70.9, -33.1);
    dblclick(map, -71.5, -35.2);

    // The newer point's fast response wins…
    expect(await screen.findByTestId("punto-consulta")).toHaveTextContent("-35.2000, -71.5000");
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
    chooseTipologia();
    dblclick(map, -70.9, -33.1);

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
    chooseTipologia();
    dblclick(map, -70.9, -33.1);

    expect(await screen.findByRole("alert")).toHaveTextContent(
      "No se pudo cargar el informe de proyectos similares"
    );
    expect(screen.queryByText("Informe de proyectos similares")).not.toBeInTheDocument();
  });

  it("renders the report when the similars carry no surveyed location, instead of hanging on the spinner (HIF-159)", async () => {
    // Production payload: the API omits the coordinate keys for unsurveyed rows. Before the
    // fix the drawing step turned them into NaN, MapLibre threw `Invalid LngLat object`, and
    // the consulta spun forever with no feedback even though the API had answered 200.
    const load = () => Promise.resolve(reportAsTheWireSendsIt());
    const map = makeMap();
    renderConsulta(map, load);
    chooseTipologia();
    dblclick(map, -70.9, -33.1);

    expect(await screen.findByText("Informe de proyectos similares")).toBeInTheDocument();
    expect(screen.queryByRole("status")).not.toBeInTheDocument();
    // Nothing could be drawn: no source added, no frame forced.
    expect(map.getSource(SIMILARES_SOURCE_ID)).toBeUndefined();
    expect(map.fitBoundsCalls).toHaveLength(0);
  });

  it("ends the loading state with a visible error when drawing the result fails — never a spinner forever (HIF-159)", async () => {
    const load = () => Promise.resolve(reportWithInvalidLatitude());
    const map = makeMap();
    renderConsulta(map, load);
    chooseTipologia();
    dblclick(map, -70.9, -33.1);

    // MapLibre rejects the impossible frame; the consulta must surface that, not spin.
    expect(await screen.findByRole("alert")).toHaveTextContent("Invalid LngLat latitude");
    expect(screen.queryByRole("status")).not.toBeInTheDocument();
    expect(screen.queryByText("Informe de proyectos similares")).not.toBeInTheDocument();
  });

  it("renders an empty result as a report with coverage, not as an error", async () => {
    const load = () => Promise.resolve(emptyReport());
    const map = makeMap();
    renderConsulta(map, load);
    chooseTipologia();
    dblclick(map, -70.9, -33.1);

    expect(await screen.findByText("Informe de proyectos similares")).toBeInTheDocument();
    expect(
      screen.getByRole("complementary", { name: "Cobertura del resultado" })
    ).toHaveTextContent("no comparable project in the inventory");
  });

  it("offers no coordinate inputs: the map is the input", () => {
    const load = vi.fn<Load>(() => Promise.resolve(fullReport()));
    const map = makeMap();
    renderConsulta(map, load);

    expect(screen.queryByLabelText("Latitud")).not.toBeInTheDocument();
    expect(screen.queryByLabelText("Longitud")).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Consultar" })).not.toBeInTheDocument();
  });

  it("removes the marker and restores the zoom gesture when it unmounts", () => {
    const load = vi.fn<Load>(() => Promise.resolve(fullReport()));
    const map = makeMap();
    const { unmount } = renderConsulta(map, load);
    chooseTipologia();
    dblclick(map, -70.9, -33.1);

    unmount();
    expect(FakeMarker.instances[0]?.removed).toBe(true);
    expect(map.doubleClickZoom.disabled).toBe(false);
  });
});
