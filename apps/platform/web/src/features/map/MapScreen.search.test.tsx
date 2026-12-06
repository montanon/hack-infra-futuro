import { act } from "react";
import { fireEvent, screen } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { renderWithQuery } from "@hif/web/testing";

import type { ExpedienteFicha, Project as ProjectDetail } from "@/api/client";
import { POINT_ZOOM } from "@/map/clusters";
import type { FakeMap } from "@/test/fakeMaplibre";
import { FakeMarker, instances } from "@/test/fakeMaplibre";
import { type MapRow, mapColumns } from "@/test/mapColumns";

import { MapScreen } from "./MapScreen";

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
  listMapProjects: vi.fn(),
  getProject: vi.fn(),
  getExpediente: vi.fn(),
}));
vi.mock("@/api/client", () => ({ listSimilares, listMapProjects, getProject, getExpediente }));

vi.mock("@deck.gl/maplibre", () => ({
  MapLibreOverlay: class {
    setProps(): void {
      // deck.gl rendering is out of scope here
    }
  },
}));
vi.mock("@/map/projectLayers", () => ({
  createProjectLayers: vi.fn(() => []),
  PICKING_RADIUS_PIXELS: 8,
  hoverKeyOf: () => null,
  POINT_RADIUS_PIXELS: 4,
  MAX_POINT_RADIUS_PIXELS: 9,
}));
vi.mock("@deck.gl/layers", () => ({
  LineLayer: vi.fn(),
  ScatterplotLayer: vi.fn(),
}));

const ROWS: MapRow[] = [
  {
    id: 7,
    seia_id: 2160211381,
    name: "Parque Solar Norte",
    lon: -70.4,
    lat: -23.65,
    instrument: "DIA",
    listing_status: "Aprobado",
    typology_name: "Centrales generadoras",
    comunas_text: "Antofagasta",
    filed_year: 2020,
  },
  {
    id: 9,
    seia_id: 2154998120,
    name: "Central Hidráulica Biobío",
    lon: -72.9,
    lat: -36.82,
    instrument: "EIA",
    listing_status: "En Calificación",
    typology_name: "Centrales generadoras",
    comunas_text: "Concepción",
    filed_year: 2023,
  },
  {
    id: 12,
    seia_id: null,
    name: "Planta Piloto Ñuñoa",
    lon: -70.6,
    lat: -33.45,
    instrument: null,
    listing_status: "Aprobado",
    typology_name: null,
    comunas_text: "Ñuñoa",
    filed_year: 2024,
  },
];

const FICHA_BIOBIO: ExpedienteFicha = {
  expediente: {
    seia_id: 2154998120,
    name: "Central Hidráulica Biobío",
    instrument: "EIA",
    listing_status: "En Calificación",
    filed_on: "2023-05-10",
    url: null,
    titular_name: "Hidro Sur S.A.",
    qualified_on: null,
    investment_usd: null,
    typology_letter: null,
    typology_name: "Centrales generadoras",
    region_label: "VIII",
    location_quality: "surveyed",
    lon: -72.9,
    lat: -36.82,
  },
  pack: null,
  records: [],
  fetch: null,
};

const DETAIL_NUNOA: ProjectDetail = {
  id: 12,
  name: "Planta Piloto Ñuñoa",
  regions: [{ code: 13, name: "Metropolitana", roman: "XIII" }],
  comunas: [{ cut: "13120", name: "Ñuñoa", region_code: 13 }],
  expedientes: [],
};

function lastMap(): FakeMap {
  const map = instances[instances.length - 1];
  if (!map) throw new Error("expected the screen to construct a map");
  return map;
}

async function renderLoadedMap(): Promise<FakeMap> {
  renderWithQuery(<MapScreen />);
  const map = lastMap();
  act(() => {
    map.emit("load");
  });
  // Wait for the projects query to settle into the screen.
  await screen.findByText("3 proyectos");
  return map;
}

describe("MapScreen project search (HIF-273)", () => {
  beforeEach(() => {
    instances.length = 0;
    FakeMarker.instances.length = 0;
    listMapProjects.mockReset();
    listMapProjects.mockResolvedValue(mapColumns(ROWS));
    getProject.mockReset();
    getExpediente.mockReset();
    listSimilares.mockReset();
  });

  it("filters loaded projects locally with zero extra network calls per keystroke", async () => {
    const fetchSpy = vi.spyOn(globalThis, "fetch");
    await renderLoadedMap();
    expect(listMapProjects).toHaveBeenCalledTimes(1);

    const search = screen.getByRole("combobox", { name: "Buscar proyecto" });
    fireEvent.change(search, { target: { value: "c" } });
    fireEvent.change(search, { target: { value: "co" } });
    fireEvent.change(search, { target: { value: "concepcion" } });

    expect(screen.getByRole("option", { name: /Central Hidráulica Biobío/ })).toBeInTheDocument();
    expect(listMapProjects).toHaveBeenCalledTimes(1);
    expect(getExpediente).not.toHaveBeenCalled();
    expect(getProject).not.toHaveBeenCalled();
    expect(listSimilares).not.toHaveBeenCalled();
    expect(fetchSpy).not.toHaveBeenCalled();
    fetchSpy.mockRestore();
  });

  it("flies to the project and opens its e-SEIA ficha when chosen via keyboard", async () => {
    getExpediente.mockResolvedValue(FICHA_BIOBIO);
    const map = await renderLoadedMap();

    const search = screen.getByRole("combobox", { name: "Buscar proyecto" });
    // Matches both "Parque Solar Norte" and "Central Hidráulica Biobío" ("a" / "centrales" -> use "a").
    fireEvent.change(search, { target: { value: "a" } });
    fireEvent.keyDown(search, { key: "ArrowDown" });
    fireEvent.keyDown(search, { key: "Enter" });

    expect(map.flyToCalls).toHaveLength(1);
    expect(map.flyToCalls[0]?.center).toEqual([-72.9, -36.82]);
    expect(map.flyToCalls[0]?.zoom).toBeGreaterThanOrEqual(POINT_ZOOM);

    expect(getExpediente).toHaveBeenCalledWith(2154998120);
    const ficha = await screen.findByRole("region", { name: "Ficha del proyecto" });
    expect(
      await screen.findByRole("heading", { name: "Central Hidráulica Biobío" })
    ).toBeInTheDocument();
    expect(ficha).toHaveTextContent("Hidro Sur S.A.");
  });

  it("flies to the project and opens its detail panel when it has no e-SEIA id", async () => {
    getProject.mockResolvedValue(DETAIL_NUNOA);
    const map = await renderLoadedMap();

    const search = screen.getByRole("combobox", { name: "Buscar proyecto" });
    fireEvent.change(search, { target: { value: "nunoa" } });
    fireEvent.click(screen.getByRole("option", { name: /Planta Piloto Ñuñoa/ }));

    expect(map.flyToCalls).toHaveLength(1);
    expect(map.flyToCalls[0]?.center).toEqual([-70.6, -33.45]);
    expect(await screen.findByText(/Metropolitana · Ñuñoa/)).toBeInTheDocument();
    expect(getProject).toHaveBeenCalledWith(12);
    expect(getExpediente).not.toHaveBeenCalled();
  });

  it("closes and clears on Escape without flying or opening any detail", async () => {
    const map = await renderLoadedMap();

    const search = screen.getByRole("combobox", { name: "Buscar proyecto" });
    fireEvent.change(search, { target: { value: "Solar" } });
    expect(screen.getByRole("listbox")).toBeInTheDocument();

    fireEvent.keyDown(search, { key: "Escape" });

    expect(screen.queryByRole("listbox")).not.toBeInTheDocument();
    expect(search).toHaveValue("");
    expect(map.flyToCalls).toHaveLength(0);
    expect(getExpediente).not.toHaveBeenCalled();
    expect(getProject).not.toHaveBeenCalled();
  });
});
