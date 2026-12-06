import { renderWithQuery } from "@hif/web/testing";
import { fireEvent, screen } from "@testing-library/react";
import { useEffect } from "react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import type { MapProject, Project as ProjectDetail } from "@/api/client";
import type { ProjectsState } from "@/components/ProjectOverlay";
import type { ProjectSelection } from "@/map/projectLayers";

import { CHILE, toMapProject } from "./data";
import { MapScreen } from "./MapScreen";

const api = vi.hoisted(() => ({
  listMapProjects: vi.fn(),
  getProject: vi.fn(),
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

describe("MapScreen", () => {
  beforeEach(() => {
    api.listMapProjects.mockReset();
    api.getProject.mockReset();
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

  it("opens the project's detail panel from the API when its symbol is clicked", async () => {
    api.listMapProjects.mockResolvedValue({ projects: [ROW], truncated: false, offshore: 0 });
    api.getProject.mockResolvedValue(DETAIL);
    renderWithQuery(<MapScreen />);

    fireEvent.click(await screen.findByRole("button", { name: "símbolo 7" }));

    expect(await screen.findByText(/Metropolitana · Santiago/)).toBeInTheDocument();
    expect(api.getProject).toHaveBeenCalledWith(7);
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
