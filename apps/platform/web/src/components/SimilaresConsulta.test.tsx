import { act } from "react";
import { fireEvent, render, screen } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import type { SimilaresQuery, SimilaresResult } from "@/api/client";
import type { FakeMap } from "@/test/fakeMaplibre";
import { FakeMarker, instances } from "@/test/fakeMaplibre";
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

function lastMap(): FakeMap {
  const map = instances[instances.length - 1];
  if (!map) throw new Error("expected the component to construct a map");
  return map;
}

/** Renders the consulta and carries its map through `load`, the moment it is usable. */
function renderReady(load: Load): FakeMap {
  render(<SimilaresConsulta load={load} />);
  const map = lastMap();
  act(() => {
    map.emit("load");
  });
  return map;
}

function dblclick(map: FakeMap, lng: number, lat: number) {
  act(() => {
    map.emit("dblclick", { lngLat: { lng, lat } });
  });
}

function chooseTipologia(value = "x.1") {
  fireEvent.change(screen.getByLabelText("Tipología (letra)"), { target: { value } });
}

describe("SimilaresConsulta", () => {
  beforeEach(() => {
    instances.length = 0;
    FakeMarker.instances.length = 0;
  });

  it("takes the map's double-click away from zooming, so the gesture means consulta", () => {
    const load = vi.fn<Load>(() => Promise.resolve(fullReport()));
    const map = renderReady(load);
    expect(map.doubleClickZoom.disabled).toBe(true);
  });

  it("fires the consulta for the double-clicked point and the chosen tipología", async () => {
    const load = vi.fn<Load>(() => Promise.resolve(fullReport()));
    const map = renderReady(load);
    chooseTipologia();
    dblclick(map, -70.9, -33.1);

    expect(load).toHaveBeenCalledWith({ lon: -70.9, lat: -33.1, letraTipologia: "x.1" });
    expect(await screen.findByText("Informe de proyectos similares")).toBeInTheDocument();
  });

  it("marks the chosen point visibly, on the map and in words", () => {
    const load = vi.fn<Load>(() => Promise.resolve(fullReport()));
    const map = renderReady(load);
    chooseTipologia();
    dblclick(map, -70.9, -33.1);

    const marker = FakeMarker.instances[0];
    expect(marker?.lngLat).toEqual({ lng: -70.9, lat: -33.1 });
    expect(marker?.addedTo).toBe(map);
    expect(screen.getByTestId("punto-consulta")).toHaveTextContent("-33.1000, -70.9000");
  });

  it("redoes the consulta on another double-click, moving the one marker instead of adding", async () => {
    const load = vi.fn<Load>(() => Promise.resolve(fullReport()));
    const map = renderReady(load);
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
    const map = renderReady(load);
    dblclick(map, -70.9, -33.1);

    expect(load).not.toHaveBeenCalled();
    expect(screen.getByRole("alert")).toHaveTextContent("tipología");
  });

  it("shows a loading state while the consulta runs", async () => {
    let resolve: (report: SimilaresResult) => void = () => undefined;
    const load = vi.fn<Load>(
      () =>
        new Promise<SimilaresResult>((res) => {
          resolve = res;
        })
    );
    const map = renderReady(load);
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
    const load = () => Promise.reject(new Error("No se pudo cargar el informe de proyectos similares"));
    const map = renderReady(load);
    chooseTipologia();
    dblclick(map, -70.9, -33.1);

    expect(await screen.findByRole("alert")).toHaveTextContent(
      "No se pudo cargar el informe de proyectos similares"
    );
    expect(screen.queryByText("Informe de proyectos similares")).not.toBeInTheDocument();
  });

  it("renders an empty result as a report with coverage, not as an error", async () => {
    const load = () => Promise.resolve(emptyReport());
    const map = renderReady(load);
    chooseTipologia();
    dblclick(map, -70.9, -33.1);

    expect(await screen.findByText("Informe de proyectos similares")).toBeInTheDocument();
    expect(screen.getByRole("complementary", { name: "Cobertura del resultado" })).toHaveTextContent(
      "no comparable project in the inventory"
    );
  });

  it("offers no coordinate inputs: the map is the input", () => {
    const load = vi.fn<Load>(() => Promise.resolve(fullReport()));
    renderReady(load);

    expect(screen.queryByLabelText("Latitud")).not.toBeInTheDocument();
    expect(screen.queryByLabelText("Longitud")).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Consultar" })).not.toBeInTheDocument();
  });

  it("removes the marker and restores the zoom gesture when it unmounts", () => {
    const load = vi.fn<Load>(() => Promise.resolve(fullReport()));
    const { unmount } = render(<SimilaresConsulta load={load} />);
    const map = lastMap();
    act(() => {
      map.emit("load");
    });
    chooseTipologia();
    dblclick(map, -70.9, -33.1);

    unmount();
    expect(FakeMarker.instances[0]?.removed).toBe(true);
    expect(map.doubleClickZoom.disabled).toBe(false);
  });
});
