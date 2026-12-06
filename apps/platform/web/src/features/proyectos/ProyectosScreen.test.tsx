import { renderWithQuery } from "@hif/web/testing";
import { fireEvent, screen, within } from "@testing-library/react";

import { beforeEach, describe, expect, it, vi } from "vitest";

import type { NearbyProject, Point, Project } from "./data";
import { ProyectosScreen } from "./ProyectosScreen";

const api = vi.hoisted(() => ({ listProjectsNear: vi.fn(), getProject: vi.fn() }));
vi.mock("@/api/client", () => api);

// jsdom has no WebGL: the map is replaced by its dots as buttons, and a button that pans it.
vi.mock("./ProjectMap", () => ({
  ProjectMap: (props: {
    projects: NearbyProject[];
    onSelect: (id: number) => void;
    onMove: (centre: Point) => void;
  }) => (
    <div role="region" aria-label="Mapa de proyectos">
      {props.projects.map((p) => (
        <button
          key={p.id}
          type="button"
          onClick={() => {
            props.onSelect(p.id);
          }}
        >
          punto {p.id}
        </button>
      ))}
      <button
        type="button"
        onClick={() => {
          props.onMove({ lon: -71.6, lat: -33.0 });
        }}
      >
        mover
      </button>
    </div>
  ),
}));

const PARQUE: NearbyProject = {
  id: 7,
  name: "Parque Solar Norte",
  lon: -70.6,
  lat: -33.4,
  distance_m: 1234,
  expediente: {
    name: "Parque Solar Norte",
    seia_id: 2147000001,
    instrument: "DIA",
    listing_status: "Aprobado",
    filed_on: "2020-01-02",
    url: null,
  },
};

const DETAIL: Project = {
  id: 7,
  name: "Parque Solar Norte",
  regions: [{ code: 13, name: "Metropolitana", roman: "XIII" }],
  comunas: [{ cut: "13101", name: "Santiago", region_code: 13 }],
  expedientes: [
    {
      name: "Parque Solar Norte",
      seia_id: 2147000001,
      instrument: "DIA",
      typology_name: "Centrales generadoras",
      typology_letter: "c",
      listing_status: "Aprobado",
      filed_on: "2020-01-02",
      qualified_on: null,
      investment_usd: null,
      titular_name: null,
      region_label: null,
      lon: -70.6,
      lat: -33.4,
      location_quality: "surveyed",
      url: null,
    },
  ],
};

describe("ProyectosScreen", () => {
  beforeEach(() => {
    api.listProjectsNear.mockReset();
    api.getProject.mockReset();
  });

  it("lists the projects near the map's centre, nearest first, with their distance", async () => {
    api.listProjectsNear.mockResolvedValue([PARQUE]);
    renderWithQuery(<ProyectosScreen />);

    const table = await screen.findByRole("table", { name: "Proyectos cercanos" });
    expect(within(table).getByText("Parque Solar Norte")).toBeInTheDocument();
    expect(within(table).getByText("1.2 km")).toBeInTheDocument();
    expect(api.listProjectsNear).toHaveBeenCalledWith({ lon: -70.65, lat: -33.45 }, 50_000, 100);
  });

  it("asks again around the new centre when the map moves", async () => {
    api.listProjectsNear.mockResolvedValue([PARQUE]);
    renderWithQuery(<ProyectosScreen />);
    await screen.findByRole("table", { name: "Proyectos cercanos" });

    api.listProjectsNear.mockReturnValue(new Promise(() => undefined)); // the new answer is slow
    fireEvent.click(screen.getByRole("button", { name: "mover" }));

    expect(api.listProjectsNear).toHaveBeenLastCalledWith({ lon: -71.6, lat: -33 }, 50_000, 100);
    // Meanwhile the last answer's rows and dots stay, instead of a blank map and a skeleton.
    expect(screen.getByRole("table", { name: "Proyectos cercanos" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "punto 7" })).toBeInTheDocument();
  });

  it("opens a project's details from its row or its dot, and closes them", async () => {
    api.listProjectsNear.mockResolvedValue([PARQUE]);
    api.getProject.mockResolvedValue(DETAIL);
    renderWithQuery(<ProyectosScreen />);

    fireEvent.click(await screen.findByText("Parque Solar Norte"));
    const panel = await screen.findByRole("complementary", { name: "Parque Solar Norte" });
    expect(await within(panel).findByText("Metropolitana · Santiago")).toBeInTheDocument();
    expect(within(panel).getByText("DIA · Centrales generadoras · 2020-01-02")).toBeInTheDocument();
    expect(api.getProject).toHaveBeenCalledWith(7);

    fireEvent.click(within(panel).getByRole("button", { name: "Cerrar" }));
    expect(screen.queryByRole("complementary")).not.toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: "punto 7" }));
    expect(await screen.findByRole("complementary")).toBeInTheDocument();
  });

  it("says when no project is near, instead of an empty table", async () => {
    api.listProjectsNear.mockResolvedValue([]);
    renderWithQuery(<ProyectosScreen />);

    expect(await screen.findByText("Aún no hay nada aquí")).toBeInTheDocument();
    expect(screen.queryByRole("table")).not.toBeInTheDocument();
  });

  it("shows a failed list as an error with a retry, never as empty", async () => {
    api.listProjectsNear.mockRejectedValue(
      new Error("No se pudieron cargar los proyectos cercanos.")
    );
    renderWithQuery(<ProyectosScreen />);

    expect(await screen.findByText("No se pudieron cargar los proyectos")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Reintentar" })).toBeInTheDocument();
  });

  it("shows a project that no longer exists as an error in its panel", async () => {
    api.listProjectsNear.mockResolvedValue([PARQUE]);
    api.getProject.mockRejectedValue(new Error("Este proyecto ya no existe."));
    renderWithQuery(<ProyectosScreen />);

    fireEvent.click(await screen.findByText("Parque Solar Norte"));

    const panel = await screen.findByRole("complementary");
    expect(await within(panel).findByText("Este proyecto ya no existe.")).toBeInTheDocument();
  });
});
