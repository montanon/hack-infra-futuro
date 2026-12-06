import { act } from "react";
import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

import type { SimilaresQuery, SimilaresResult } from "@/api/client";
import { FakeMap } from "@/test/fakeMaplibre";
import { fullReport } from "@/test/similaresFixtures";

import { SimilaresConsulta } from "./SimilaresConsulta";

// The consulta's failure and hand-off paths (J-21, release review), split from
// SimilaresConsulta.test.tsx to keep each file small. Same fakes as there.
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

function makeMap(): FakeMap {
  return new FakeMap({});
}

function renderConsulta(map: FakeMap, load: Load) {
  return render(<SimilaresConsulta map={map as never} load={load} />);
}

/** The gesture flow (HIF-169): a double-click opens the selector; choosing fires the consulta. */
function consultar(map: FakeMap, lng: number, lat: number) {
  act(() => {
    map.emit("dblclick", { lngLat: { lng, lat } });
  });
  fireEvent.click(screen.getByRole("combobox", { name: "Tipología" }));
  fireEvent.click(screen.getByRole("option", { name: /x\.1 — Centro de almacenamiento de datos/ }));
}

describe("SimilaresConsulta — failures and hand-off", () => {
  it("leaves 'Cargando informe…' for an error with a retry when the report fails (J-21)", async () => {
    const load = vi
      .fn<Load>()
      .mockRejectedValueOnce(new Error("No se pudo cargar el informe de proyectos similares"))
      .mockResolvedValueOnce(fullReport());
    const map = makeMap();
    renderConsulta(map, load);
    consultar(map, -70.6, -33.4);

    expect(await screen.findByRole("alert")).toHaveTextContent("No se pudo cargar el informe");
    expect(screen.queryByText("Cargando informe…")).toBeNull();

    fireEvent.click(screen.getByRole("button", { name: "Reintentar" }));

    expect(load).toHaveBeenCalledTimes(2);
    expect(load.mock.calls[1]?.[0]).toEqual(load.mock.calls[0]?.[0]);
    expect(await screen.findByText("Proyectos similares")).toBeInTheDocument();
  });

  it("shows an error, not a stuck loading line, when the response cannot be drawn", async () => {
    // What an empty error body used to reach the panel as: a resolved call with no report.
    const load = vi.fn<Load>(() => Promise.resolve(undefined as unknown as SimilaresResult));
    const map = makeMap();
    renderConsulta(map, load);
    consultar(map, -70.6, -33.4);

    expect(await screen.findByRole("alert")).toBeInTheDocument();
    expect(screen.queryByText("Cargando informe…")).toBeNull();
    expect(screen.getByRole("button", { name: "Reintentar" })).toBeInTheDocument();
  });

  it("tells the screen a consulta started, so it can clear what would cover the report", () => {
    const load = vi.fn<Load>(() => Promise.resolve(fullReport()));
    const onConsulta = vi.fn();
    const map = makeMap();
    render(<SimilaresConsulta map={map as never} load={load} onConsulta={onConsulta} />);
    consultar(map, -70.6, -33.4);
    expect(onConsulta).toHaveBeenCalledTimes(1);
  });
});
