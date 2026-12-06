import { act } from "react";
import { fireEvent, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import type { SimilaresQuery, SimilaresResult } from "@/api/client";
import { FakeMap } from "@/test/fakeMaplibre";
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

function withStatus(status: "running" | "done"): SimilaresResult {
  const report = fullReport();
  const [first, second] = report.similars;
  return { ...report, similars: [{ ...first!, fetch_status: status }, second!] };
}

async function consultar(map: FakeMap) {
  act(() => {
    map.emit("dblclick", { lngLat: { lng: -70.6, lat: -33.4 } });
  });
  fireEvent.click(screen.getByRole("combobox", { name: "Tipología" }));
  fireEvent.click(screen.getByRole("option", { name: /x\.1 — Centro de almacenamiento de datos/ }));
  await act(async () => {
    await vi.advanceTimersByTimeAsync(0);
  });
}

describe("SimilaresConsulta polling (HIF-243)", () => {
  beforeEach(() => {
    vi.useFakeTimers();
  });
  afterEach(() => {
    vi.useRealTimers();
  });

  it("re-loads every 5 s without going back to loading, and stops when all is done", async () => {
    const load = vi
      .fn<Load>()
      .mockResolvedValueOnce(withStatus("running"))
      .mockResolvedValueOnce(withStatus("running"))
      .mockResolvedValue(withStatus("done"));
    const map = new FakeMap({});
    render(<SimilaresConsulta map={map as never} load={load} />);
    await consultar(map);
    expect(load).toHaveBeenCalledTimes(1);
    expect(screen.getByRole("status")).toHaveTextContent("Descargando documentos de los similares");

    await act(async () => {
      await vi.advanceTimersByTimeAsync(5000);
    });
    expect(load).toHaveBeenCalledTimes(2);
    expect(screen.queryByText("Cargando informe…")).toBeNull();

    await act(async () => {
      await vi.advanceTimersByTimeAsync(5000);
    });
    expect(load).toHaveBeenCalledTimes(3);
    expect(screen.queryByText(/Descargando documentos de los similares/)).toBeNull();

    await act(async () => {
      await vi.advanceTimersByTimeAsync(60000);
    });
    expect(load).toHaveBeenCalledTimes(3);
  });

  it("gives up after 36 re-loads", async () => {
    const load = vi.fn<Load>(() => Promise.resolve(withStatus("running")));
    const map = new FakeMap({});
    render(<SimilaresConsulta map={map as never} load={load} />);
    await consultar(map);
    await act(async () => {
      await vi.advanceTimersByTimeAsync(5000 * 60);
    });
    expect(load).toHaveBeenCalledTimes(1 + 36);
  });
});
