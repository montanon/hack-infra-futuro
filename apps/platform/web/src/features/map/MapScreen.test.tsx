import { renderWithQuery } from "@hif/web/testing";
import { fireEvent, screen } from "@testing-library/react";
import { useEffect } from "react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import type { ExpedienteFicha, MapProject, Project as ProjectDetail } from "@/api/client";
import type { ProjectsState } from "@/components/ProjectOverlay";
import type { ProjectSelection } from "@/map/projectLayers";

import { CHILE, toMapProject } from "./data";
import { MapScreen } from "./MapScreen";

const api = vi.hoisted(() => ({
  listMapProjects: vi.fn(),
  getProject: vi.fn(),
  getExpediente: vi.fn(),
  listSimilares: vi.fn(),
}));
const { STAND_IN_MAP } = vi.hoisted(() => ({ STAND_IN_MAP: {} }));
vi.mock("@/api/client", () => api);

// jsdom has no WebGL: the 3D map hands over a stand-in map at once, and the deck.gl overlay is
// replaced by what it was given (its state) and its symbols as buttons. Their own tests cover them.
vi.mock("@/components/ChileMap", () => ({
  ChileMap: ({ onMapReady }: { onMapReady: (map: object) => void }) => {
    useEffect(() => {
      onMapReady(STAND_IN_MAP);
    }, [onMapReady]);
    return null;
  },
}));
vi.mock("@/components/ProjectOverlay", () => ({
  ProjectOverlay: (props: {
    projects: ProjectsState;
    onSelect: (selection: ProjectSelection) => void;
  }) => (
    <div>
      <p>estado: {props.projects.kind}</p>
      {props.projects.kind === "loaded" &&
        props.projects.projects.map((p) => (
          <button
            key={p.id}
            type="button"
            onClick={() => {
              props.onSelect({ kind: "project", project: p });
            }}
          >
            símbolo {p.id}
          </button>
        ))}
    </div>
  ),
}));

// The similares consulta rides on the same map; its own suite and MapScreen.consulta.test.tsx
// drive it on a fake maplibre. Here it only says it was mounted on the screen's map.
vi.mock("@/components/SimilaresConsulta", () => ({
  SimilaresConsulta: ({ map }: { map: object }) => (
    <p>consulta {map === STAND_IN_MAP ? "en el mapa" : "en otro mapa"}</p>
  ),
}));

const ROW: MapProject = {
  id: 7,
  seia_id: 2160211381,
  name: "Parque Solar Norte",
  lon: -70.6,
  lat: -33.4,
  instrument: "DIA",
  listing_status: "Aprobado",
  typology_name: "Centrales generadoras",
  comunas_text: "Santiago",
  filed_on: "2020-01-02",
};

const DETAIL: ProjectDetail = {
  id: 7,
  name: "Parque Solar Norte",
  regions: [{ code: 13, name: "Metropolitana", roman: "XIII" }],
  comunas: [{ cut: "13101", name: "Santiago", region_code: 13 }],
  expedientes: [],
};

const FICHA: ExpedienteFicha = {
  expediente: {
    seia_id: 2160211381,
    name: "Parque Solar Norte",
    instrument: "DIA",
    listing_status: "Aprobado",
    filed_on: "2020-01-02",
    url: null,
    titular_name: "Solar Norte SpA",
    qualified_on: null,
    investment_usd: null,
    typology_letter: null,
    typology_name: "Centrales generadoras",
    region_label: "XIII",
    location_quality: "surveyed",
    lon: -70.6,
    lat: -33.4,
  },
  pack: null,
  records: [],
  fetch: null,
};

describe("MapScreen", () => {
  beforeEach(() => {
    api.listMapProjects.mockReset();
    api.getProject.mockReset();
    api.getExpediente.mockReset();
  });

  it("asks the API for all of Chile, and the overlay gets the projects", async () => {
    api.listMapProjects.mockResolvedValue({ projects: [ROW], truncated: false, offshore: 0 });
    renderWithQuery(<MapScreen />);

    expect(await screen.findByText("estado: loaded")).toBeInTheDocument();
    expect(api.listMapProjects).toHaveBeenCalledWith(CHILE);
  });

  it("hands the overlay the error when the API is down", async () => {
    api.listMapProjects.mockRejectedValue(
      new Error("No se pudieron cargar los proyectos del mapa.")
    );
    renderWithQuery(<MapScreen />);

    expect(await screen.findByText("estado: error")).toBeInTheDocument();
  });

  it("mounts the similares consulta on the screen's one map (HIF-46)", async () => {
    api.listMapProjects.mockResolvedValue({ projects: [], truncated: false, offshore: 0 });
    renderWithQuery(<MapScreen />);

    expect(await screen.findByText("consulta en el mapa")).toBeInTheDocument();
  });

  it("opens the ficha of the expediente the symbol is drawn at when it is clicked (HIF-51)", async () => {
    api.listMapProjects.mockResolvedValue({ projects: [ROW], truncated: false, offshore: 0 });
    api.getExpediente.mockResolvedValue(FICHA);
    renderWithQuery(<MapScreen />);

    fireEvent.click(await screen.findByRole("button", { name: "símbolo 7" }));

    const ficha = await screen.findByRole("region", { name: "Ficha del proyecto" });
    expect(await screen.findByRole("heading", { name: "Parque Solar Norte" })).toBeInTheDocument();
    expect(ficha).toHaveTextContent("Solar Norte SpA");
    // The map point's id is the project group; the ficha opens its drawn expediente.
    expect(api.getExpediente).toHaveBeenCalledWith(2160211381);
  });

  it("opens the project's detail panel instead when its expediente has no e-SEIA id", async () => {
    const other = { ...ROW, seia_id: null };
    api.listMapProjects.mockResolvedValue({ projects: [other], truncated: false, offshore: 0 });
    api.getProject.mockResolvedValue(DETAIL);
    renderWithQuery(<MapScreen />);

    fireEvent.click(await screen.findByRole("button", { name: "símbolo 7" }));

    expect(await screen.findByText(/Metropolitana · Santiago/)).toBeInTheDocument();
    expect(api.getProject).toHaveBeenCalledWith(7);
    expect(api.getExpediente).not.toHaveBeenCalled();
  });
});

describe("toMapProject", () => {
  it("places the project and reads its year from the filing date", () => {
    expect(toMapProject(ROW)).toEqual({
      id: 7,
      name: "Parque Solar Norte",
      position: [-70.6, -33.4],
      instrument: "DIA",
      status: "aprobado",
      comuna: "Santiago",
      sector: "Centrales generadoras",
      year: 2020,
      seiaId: 2160211381,
    });
  });

  it("puts only the statuses the legend names in the no-aprobado bucket", () => {
    const status = (listing_status: string | null) =>
      toMapProject({ ...ROW, listing_status }).status;
    expect(status("Desistido")).toBe("no_aprobado");
    expect(status("No Admitido a Tramitación")).toBe("no_aprobado");
    expect(status("En Calificación")).toBe("en_calificacion");
    expect(status("Caducado")).toBe("unknown");
    expect(status(null)).toBe("unknown");
  });

  it("keeps what e-SEIA leaves empty as unknown, never a guess", () => {
    const p = toMapProject({ ...ROW, instrument: null, filed_on: null, comunas_text: null });
    expect([p.instrument, p.year, p.comuna]).toEqual([null, null, null]);
  });
});
