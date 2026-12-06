import { act, Suspense } from "react";
import { render, screen } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import type * as DatasetModule from "@/map/dataset";
import type { ProjectDataset } from "@/map/dataset";
import type { FakeMap } from "@/test/fakeMaplibre";
import { instances } from "@/test/fakeMaplibre";
import { fullReport } from "@/test/similaresFixtures";

import { SCREENS } from "./screens";

// The mapa tab lazy-loads the map feature, so the fakes of the feature's own tests are wired
// here too. `vi.mock` is hoisted above the imports, so the fakes come from inside the factories.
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

const { listSimilares, getExpediente, overlays } = vi.hoisted(() => ({
  listSimilares: vi.fn(),
  getExpediente: vi.fn(),
  overlays: [] as object[],
}));
// The data edge reads the typed client; the HTTP boundary is what these tests stub.
vi.mock("@/api/client", () => ({ listSimilares, getExpediente }));
// deck.gl needs WebGL; what matters here is that the overlay control reaches the map.
vi.mock("@deck.gl/maplibre", () => ({
  MapLibreOverlay: class {
    constructor() {
      overlays.push(this);
    }
    setProps(): void {
      // not what these tests are about
    }
  },
}));
// The real module pulls in deck.gl's layers, too heavy for these tests; the overlay also
// reads its picking radius and hover key, and the similares rings read the point radius.
vi.mock("@/map/projectLayers", () => ({
  createProjectLayers: vi.fn(() => []),
  PICKING_RADIUS_PIXELS: 8,
  hoverKeyOf: () => null,
  POINT_RADIUS_PIXELS: 4,
  MAX_POINT_RADIUS_PIXELS: 9,
}));
// The similares rings are deck.gl layers; the real package is slow to load and the rings are
// not what these tests are about.
vi.mock("@deck.gl/layers", () => ({
  LineLayer: vi.fn(),
  ScatterplotLayer: vi.fn(),
}));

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

describe("the screen list", () => {
  it("lists the landing page and the three tabs in order, with unique ids", () => {
    expect(SCREENS.map((s) => s.label).slice(0, 4)).toEqual([
      "Inicio",
      "Ciudadanos",
      "Titulares de proyectos",
      "Mapa de proyectos",
    ]);
    const ids = SCREENS.map((s) => s.id);
    expect(new Set(ids).size).toBe(ids.length);
  });

  it("offers the component gallery in development builds only", () => {
    expect(SCREENS.some((s) => s.id === "galeria")).toBe(import.meta.env.DEV);
  });

  it("has no similares screen of its own: the report lives inside the map view (HIF-46)", () => {
    expect(SCREENS.some((s) => s.id === "similares")).toBe(false);
  });
});

describe("the mapa tab", () => {
  beforeEach(() => {
    instances.length = 0;
    overlays.length = 0;
    listSimilares.mockReset();
    listSimilares.mockImplementation(() => Promise.resolve(fullReport()));
  });

  it("mounts the basemap, the project overlay and the similares consulta together (HIF-46)", async () => {
    const mapa = SCREENS.find((s) => s.id === "mapa");
    if (!mapa) throw new Error("the screen list lost its mapa tab");
    const View = mapa.view;
    render(
      <Suspense fallback={null}>
        <View />
      </Suspense>
    );

    // The lazy feature resolves and builds exactly one basemap — the tab IS the map view.
    await vi.waitFor(() => {
      expect(instances).toHaveLength(1);
    });
    const map = lastMap();
    act(() => {
      map.emit("load");
    });

    // The deck.gl project overlay rides on that same map as a control.
    expect(overlays).toHaveLength(1);
    expect(map.controls).toContain(overlays[0]);

    // The similares consulta renders inside the tab, over the same map — and its tipología
    // selector is not permanent (HIF-169): it appears only once a point is double-clicked.
    expect(screen.queryByRole("combobox", { name: "Tipología" })).not.toBeInTheDocument();
    act(() => {
      map.emit("dblclick", { lngLat: { lng: -70.9, lat: -33.1 } });
    });
    expect(await screen.findByRole("combobox", { name: "Tipología" })).toBeInTheDocument();
  });
});
