import { act, fireEvent, render, screen } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import type { SimilaresQuery, SimilaresResult } from "@/api/client";
import { FakeMap, FakeMarker, instances } from "@/test/fakeMaplibre";
import { fullReport } from "@/test/similaresFixtures";

import { SimilaresConsulta } from "./SimilaresConsulta";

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

vi.mock("@deck.gl/maplibre", async () => {
  const fake = await import("@/test/fakeMaplibre");
  return { MapLibreOverlay: fake.FakeMapLibreOverlay };
});

type Load = (q: SimilaresQuery) => Promise<SimilaresResult>;

function makeReadyMap(): FakeMap {
  return new FakeMap({});
}

/** A map whose basemap has not finished loading yet: `loaded()` and `isStyleLoaded()` are false. */
function makeLoadingMap(): FakeMap {
  return Object.assign(new FakeMap({}), {
    loaded: () => false,
    isStyleLoaded: () => false,
  });
}

describe("SimilaresConsulta discoverability and map-ready gate (HIF-262)", () => {
  beforeEach(() => {
    instances.length = 0;
    FakeMarker.instances.length = 0;
  });

  it("shows a visible hint and a focusable 'Consultar este punto' button", () => {
    const load = vi.fn<Load>(() => Promise.resolve(fullReport()));
    const map = makeReadyMap();
    render(<SimilaresConsulta map={map as never} load={load} />);

    expect(screen.getByText(/doble clic/i)).toBeInTheDocument();

    const button = screen.getByRole("button", { name: "Consultar este punto" });
    expect(button.tagName).toBe("BUTTON");
    expect(button).not.toBeDisabled();
    button.focus();
    expect(button).toHaveFocus();
  });

  it("opens the selector via 'Consultar este punto' and runs the report by keyboard", async () => {
    const load = vi.fn<Load>(() => Promise.resolve(fullReport()));
    const map = makeReadyMap();
    map.camera = { ...map.camera, lng: -70.65, lat: -33.45 };
    render(<SimilaresConsulta map={map as never} load={load} />);

    const button = screen.getByRole("button", { name: "Consultar este punto" });
    button.focus();
    fireEvent.click(button);

    const combobox = screen.getByRole("combobox", { name: "Tipología" });
    expect(combobox).toBeInTheDocument();
    expect(screen.getByTestId("punto-consulta")).toHaveTextContent("-33.4500, -70.6500");
    expect(load).not.toHaveBeenCalled();

    // Complete the flow with keyboard alone: focus opens the list, ArrowDown + Enter picks a.2.
    fireEvent.focus(combobox);
    fireEvent.keyDown(combobox, { key: "ArrowDown" });
    fireEvent.keyDown(combobox, { key: "Enter" });

    expect(load).toHaveBeenCalledWith({ lon: -70.65, lat: -33.45, letraTipologia: "a.2" });
    expect(await screen.findByText("Proyectos similares")).toBeInTheDocument();
  });

  it("shows loading and queues a double-click made before the map loads", async () => {
    const load = vi.fn<Load>(() => Promise.resolve(fullReport()));
    const map = makeLoadingMap();
    render(<SimilaresConsulta map={map as never} load={load} />);

    act(() => {
      map.emit("dblclick", { lngLat: { lng: -71.2, lat: -34.5 } });
    });

    expect(screen.queryByRole("combobox", { name: "Tipología" })).not.toBeInTheDocument();
    expect(screen.getByRole("status")).toHaveTextContent(/cargando mapa/i);
    expect(load).not.toHaveBeenCalled();

    act(() => {
      map.emit("load");
    });

    expect(screen.queryByRole("status")).not.toBeInTheDocument();
    expect(screen.getByRole("combobox", { name: "Tipología" })).toBeInTheDocument();
    expect(screen.getByTestId("punto-consulta")).toHaveTextContent("-34.5000, -71.2000");

    fireEvent.click(screen.getByRole("combobox", { name: "Tipología" }));
    fireEvent.click(
      screen.getByRole("option", { name: /x\.1 — Centro de almacenamiento de datos/ })
    );
    expect(load).toHaveBeenCalledWith({ lon: -71.2, lat: -34.5, letraTipologia: "x.1" });
    expect(await screen.findByText("Proyectos similares")).toBeInTheDocument();
  });

  it("shows loading and queues 'Consultar este punto' pressed before style.load", () => {
    const load = vi.fn<Load>(() => Promise.resolve(fullReport()));
    const map = makeLoadingMap();
    map.camera = { ...map.camera, lng: -70.8, lat: -33.6 };
    render(<SimilaresConsulta map={map as never} load={load} />);

    const button = screen.getByRole("button", { name: "Consultar este punto" });
    fireEvent.click(button);

    expect(button).toBeDisabled();
    expect(button).toHaveAttribute("aria-busy", "true");
    expect(screen.getByRole("status")).toHaveTextContent(/cargando mapa/i);
    expect(screen.queryByRole("combobox", { name: "Tipología" })).not.toBeInTheDocument();

    act(() => {
      map.emit("style.load");
    });

    expect(button).not.toBeDisabled();
    expect(button).toHaveAttribute("aria-busy", "false");
    expect(screen.queryByRole("status")).not.toBeInTheDocument();
    expect(screen.getByRole("combobox", { name: "Tipología" })).toBeInTheDocument();
    expect(screen.getByTestId("punto-consulta")).toHaveTextContent("-33.6000, -70.8000");
  });
});
