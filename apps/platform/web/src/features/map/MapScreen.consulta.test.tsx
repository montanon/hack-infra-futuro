import { act } from "react";
import { fireEvent, screen } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { renderWithQuery } from "@hif/web/testing";

import type { SimilaresQuery } from "@/api/client";
import type { Project } from "@/map/project";
import type { ProjectSelection } from "@/map/projectLayers";
import { createProjectLayers } from "@/map/projectLayers";
import type { FakeMap } from "@/test/fakeMaplibre";
import { FakeMarker, instances } from "@/test/fakeMaplibre";
import { NO_MAP_PROJECTS } from "@/test/mapColumns";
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

const { listSimilares, listMapProjects, getProject, getExpediente } = vi.hoisted(() => ({
  listSimilares: vi.fn(),
  listMapProjects: vi.fn(() => Promise.resolve(NO_MAP_PROJECTS)),
  getProject: vi.fn(),
  getExpediente: vi.fn(),
}));
// The data edge reads the typed client; the HTTP boundary is what these tests stub.
vi.mock("@/api/client", () => ({ listSimilares, listMapProjects, getProject, getExpediente }));

// deck.gl needs WebGL; the project overlay's own calls are not what these tests are about.
vi.mock("@deck.gl/maplibre", () => ({
  MapLibreOverlay: class {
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

function lastMap(): FakeMap {
  const map = instances[instances.length - 1];
  if (!map) throw new Error("expected the screen to construct a map");
  return map;
}

function renderReady(): FakeMap {
  renderWithQuery(<MapScreen />);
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

  it("fires the consulta only after a double-click AND a tipología chosen in it (HIF-169)", async () => {
    const map = renderReady();
    // Exactly one map exists: the consulta rides on the map view, never builds its own.
    expect(instances).toHaveLength(1);
    // The selector is not permanent: outside the double-click it takes no space.
    expect(screen.queryByRole("combobox", { name: "Tipología" })).toBeNull();

    act(() => {
      map.emit("dblclick", { lngLat: { lng: -70.9, lat: -33.1 } });
    });
    // The gesture alone never consults; the choice is the trigger.
    expect(listSimilares).not.toHaveBeenCalled();
    chooseDatacenter();

    expect(listSimilares).toHaveBeenCalledWith({
      lon: -70.9,
      lat: -33.1,
      letraTipologia: "x.1",
    } satisfies SimilaresQuery);
    expect(await screen.findByText("Proyectos similares")).toBeInTheDocument();
  });

  it("marks the screen root while a report is open so the ficha makes room (HIF-225)", async () => {
    const map = renderReady();
    const root = document.querySelector(".map-screen");
    expect(root).not.toBeNull();
    expect(root).not.toHaveClass("map-screen--report-open");
    act(() => {
      map.emit("dblclick", { lngLat: { lng: -70.9, lat: -33.1 } });
    });
    chooseDatacenter();
    await screen.findByText("Proyectos similares");
    expect(root).toHaveClass("map-screen--report-open");

    fireEvent.click(screen.getByRole("button", { name: "Limpiar consulta" }));
    expect(root).not.toHaveClass("map-screen--report-open");
  });

  it("marks the double-clicked point on that same map, beside the report", () => {
    const map = renderReady();
    act(() => {
      map.emit("dblclick", { lngLat: { lng: -70.9, lat: -33.1 } });
    });
    chooseDatacenter();

    const marker = FakeMarker.instances[0];
    expect(marker?.addedTo).toBe(map);
    expect(marker?.lngLat).toEqual({ lng: -70.9, lat: -33.1 });
    expect(map.doubleClickZoom.disabled).toBe(true);
  });

  it("closes the project selection when a consulta starts, so the card never covers the report", async () => {
    const map = renderReady();
    const handlers = vi.mocked(createProjectLayers).mock.lastCall?.[3];
    if (handlers?.onSelect === undefined) throw new Error("expected the overlay to pass onSelect");
    const { onSelect } = handlers;
    act(() => {
      onSelect({ kind: "cluster", count: 2, projects: [] });
    });
    expect(screen.getByRole("article", { name: "Zona con varios proyectos" })).toBeInTheDocument();

    act(() => {
      map.emit("dblclick", { lngLat: { lng: -70.9, lat: -33.1 } });
    });
    chooseDatacenter();

    expect(await screen.findByText("Proyectos similares")).toBeInTheDocument();
    expect(screen.queryByRole("article", { name: "Zona con varios proyectos" })).toBeNull();
  });

  it("queues a pre-load double-click with feedback and opens it when ready (HIF-262)", async () => {
    renderWithQuery(<MapScreen />);
    const map = lastMap();

    expect(screen.getByRole("button", { name: "Consultar este punto" })).toBeInTheDocument();

    act(() => {
      map.emit("dblclick", { lngLat: { lng: -70.9, lat: -33.1 } });
    });

    expect(screen.queryByRole("combobox", { name: "Tipología" })).toBeNull();
    expect(screen.getByText(/la consulta se abrirá/i)).toBeInTheDocument();

    act(() => {
      map.emit("load");
    });

    expect(screen.getByRole("combobox", { name: "Tipología" })).toBeInTheDocument();
    expect(screen.getByTestId("punto-consulta")).toHaveTextContent("-33.1000, -70.9000");

    chooseDatacenter();
    expect(listSimilares).toHaveBeenCalledWith({
      lon: -70.9,
      lat: -33.1,
      letraTipologia: "x.1",
    } satisfies SimilaresQuery);
    expect(await screen.findByText("Proyectos similares")).toBeInTheDocument();
  });
});

const PROJECT: Project = {
  id: 2161802015,
  name: "Planta de Almacenamiento",
  position: [-70.6, -33.4],
  instrument: "EIA",
  status: "en_calificacion",
  comuna: null,
  sector: null,
  year: null,
  seiaId: 2161802015,
};

function inventoryOnlyFicha() {
  return {
    expediente: {
      seia_id: PROJECT.seiaId,
      name: PROJECT.name,
      instrument: "EIA",
      listing_status: "En Calificación",
      filed_on: "2024-04-11",
      url: null,
      titular_name: null,
      qualified_on: null,
      investment_usd: null,
      typology_letter: null,
      typology_name: null,
      region_label: null,
      location_quality: "surveyed",
      lon: -70.6,
      lat: -33.4,
    },
    pack: null,
    records: [],
    fetch: null,
  };
}

/** The selection handler the overlay passes into the mocked layer factory. */
function onSelect(): (selection: ProjectSelection) => void {
  const handlers = vi.mocked(createProjectLayers).mock.calls[0]?.[3];
  if (handlers?.onSelect === undefined) throw new Error("expected the overlay to pass onSelect");
  return handlers.onSelect;
}

describe("MapScreen picking a project", () => {
  beforeEach(() => {
    instances.length = 0;
    FakeMarker.instances.length = 0;
    listSimilares.mockReset();
    getExpediente.mockReset();
    getExpediente.mockImplementation(() => Promise.resolve(inventoryOnlyFicha()));
  });

  it("opens the project's ficha — its one detail panel, not the old card", async () => {
    renderWithQuery(<MapScreen />);
    const map = lastMap();
    act(() => {
      map.emit("load");
    });

    act(() => {
      onSelect()({ kind: "project", project: PROJECT });
    });

    expect(getExpediente).toHaveBeenCalledWith(PROJECT.seiaId);
    const ficha = await screen.findByRole("region", { name: "Ficha del proyecto" });
    expect(await screen.findByRole("heading", { name: "Planta de Almacenamiento" }));
    expect(ficha).toHaveTextContent("2024-04-11");
    // The ficha replaces the single-project card; the cluster card is untouched.
    expect(screen.queryByLabelText("Detalle del proyecto")).toBeNull();
  });

  it("closes the ficha, leaving no empty card over the map's controls (J-19)", async () => {
    renderWithQuery(<MapScreen />);
    const map = lastMap();
    act(() => {
      map.emit("load");
    });
    act(() => {
      onSelect()({ kind: "project", project: PROJECT });
    });
    await screen.findByRole("region", { name: "Ficha del proyecto" });

    fireEvent.click(screen.getByRole("button", { name: "Cerrar" }));

    expect(screen.queryByRole("region", { name: "Ficha del proyecto" })).toBeNull();
    expect(screen.queryByRole("button", { name: "Cerrar" })).toBeNull();
  });

  it("a hexagon bin still opens its outcome breakdown, never a ficha", () => {
    renderWithQuery(<MapScreen />);
    const map = lastMap();
    act(() => {
      map.emit("load");
    });

    act(() => {
      onSelect()({ kind: "cluster", count: 3, projects: [PROJECT] });
    });

    expect(screen.getByLabelText("Zona con varios proyectos")).toBeInTheDocument();
    expect(screen.queryByRole("region", { name: "Ficha del proyecto" })).toBeNull();
    expect(getExpediente).not.toHaveBeenCalled();
  });

  it("a double-click over an existing project offers the consulta too: ficha below, selector at the point", () => {
    renderWithQuery(<MapScreen />);
    const map = lastMap();
    act(() => {
      map.emit("load");
    });

    // Two clicks land on the project (the ficha) and the double-click lands on the map.
    act(() => {
      onSelect()({ kind: "project", project: PROJECT });
      map.emit("dblclick", { lngLat: { lng: -70.6, lat: -33.4 } });
    });

    expect(screen.getByRole("region", { name: "Ficha del proyecto" })).toBeInTheDocument();
    expect(screen.getByRole("combobox", { name: "Tipología" })).toBeInTheDocument();
  });

  it("a click on empty ground leaves the open ficha and the open selector untouched", async () => {
    renderWithQuery(<MapScreen />);
    const map = lastMap();
    act(() => {
      map.emit("load");
    });
    act(() => {
      onSelect()({ kind: "project", project: PROJECT });
      map.emit("dblclick", { lngLat: { lng: -70.6, lat: -33.4 } });
    });
    await screen.findByRole("region", { name: "Ficha del proyecto" });

    // A bare click on no feature emits no selection and clears nothing.
    act(() => {
      map.emit("click", { lngLat: { lng: -71.0, lat: -34.0 } });
    });

    expect(screen.getByRole("region", { name: "Ficha del proyecto" })).toBeInTheDocument();
    expect(screen.getByRole("dialog", { name: "Selector de tipología" })).toBeInTheDocument();
    expect(getExpediente).toHaveBeenCalledTimes(1);
    expect(listSimilares).not.toHaveBeenCalled();
  });
});
