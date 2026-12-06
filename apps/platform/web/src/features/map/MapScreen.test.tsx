import { act } from "react";
import { fireEvent, render, screen } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import type { SimilaresQuery } from "@/api/client";
import type * as DatasetModule from "@/map/dataset";
import type { ProjectDataset } from "@/map/dataset";
import type { FakeMap } from "@/test/fakeMaplibre";
import { FakeMarker, instances } from "@/test/fakeMaplibre";
import { fullReport } from "@/test/similaresFixtures";

import { MapScreen } from "./MapScreen";

// `vi.mock` is hoisted above the imports, so the fakes are wired from inside the factories.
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

const { listSimilares } = vi.hoisted(() => ({ listSimilares: vi.fn() }));
// The data edge reads the typed client; the HTTP boundary is what these tests stub.
vi.mock("@/api/client", () => ({ listSimilares }));

// deck.gl needs WebGL; the project overlay's own calls are not what these tests are about.
vi.mock("@deck.gl/maplibre", () => ({
  MapLibreOverlay: class {
    setProps(): void {
      // not what these tests are about
    }
  },
}));
vi.mock("@/map/projectLayers", () => ({ createProjectLayers: vi.fn(() => []) }));

const DATASET: ProjectDataset = {
  projects: [],
  scope: "Proyectos con información de localización validada",
  attribution: "Servicio de Evaluación Ambiental, e-SEIA",
  captured: "2026-12-05",
  locationSuspectCount: 0,
  locationUnvalidatedCount: 0,
};
vi.mock("@/map/dataset", async () => {
  const actual = await vi.importActual<typeof DatasetModule>("@/map/dataset");
  return { ...actual, loadProjectDataset: vi.fn(() => Promise.resolve(DATASET)) };
});

function lastMap(): FakeMap {
  const map = instances[instances.length - 1];
  if (!map) throw new Error("expected the screen to construct a map");
  return map;
}

function renderReady(): FakeMap {
  render(<MapScreen />);
  const map = lastMap();
  act(() => {
    map.emit("load");
  });
  return map;
}

/** Chooses the data-center tipología through the combobox, as a user would. */
function chooseDatacenter() {
  fireEvent.click(screen.getByRole("combobox", { name: "Tipología" }));
  fireEvent.click(screen.getByRole("option", { name: /x\.1 — Centro de almacenamiento de datos/ }));
}

describe("MapScreen as the consulta's input", () => {
  beforeEach(() => {
    instances.length = 0;
    FakeMarker.instances.length = 0;
    listSimilares.mockReset();
    listSimilares.mockImplementation(() => Promise.resolve(fullReport()));
  });

  it("fires the consulta on a double-click of the one map the screen already shows", async () => {
    const map = renderReady();
    // Exactly one map exists: the consulta rides on the map view, never builds its own.
    expect(instances).toHaveLength(1);

    chooseDatacenter();
    act(() => {
      map.emit("dblclick", { lngLat: { lng: -70.9, lat: -33.1 } });
    });

    expect(listSimilares).toHaveBeenCalledWith({
      lon: -70.9,
      lat: -33.1,
      letraTipologia: "x.1",
    } satisfies SimilaresQuery);
    expect(await screen.findByText("Informe de proyectos similares")).toBeInTheDocument();
  });

  it("marks the double-clicked point on that same map, beside the report", () => {
    const map = renderReady();
    chooseDatacenter();
    act(() => {
      map.emit("dblclick", { lngLat: { lng: -70.9, lat: -33.1 } });
    });

    const marker = FakeMarker.instances[0];
    expect(marker?.addedTo).toBe(map);
    expect(marker?.lngLat).toEqual({ lng: -70.9, lat: -33.1 });
    expect(map.doubleClickZoom.disabled).toBe(true);
  });
});
