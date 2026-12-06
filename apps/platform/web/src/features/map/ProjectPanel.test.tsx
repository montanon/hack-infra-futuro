import { fireEvent, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

import { renderWithQuery } from "@hif/web/testing";

import type { Project as ProjectDetail } from "@/api/client";

import { ProjectPanel } from "./ProjectPanel";

const { getProject } = vi.hoisted(() => ({ getProject: vi.fn() }));
// The data edge reads the typed client; the HTTP boundary is what these tests stub.
vi.mock("@/api/client", () => ({ getProject }));

type Expediente = ProjectDetail["expedientes"][number];

function expediente(overrides: Partial<Expediente> = {}): Expediente {
  return {
    seia_id: 2147000000,
    name: "Línea de transmisión eléctrica",
    instrument: "EIA",
    listing_status: "En Calificación",
    filed_on: "2021-06-01",
    url: null,
    titular_name: null,
    qualified_on: null,
    investment_usd: null,
    typology_letter: null,
    typology_name: "Líneas de transmisión",
    region_label: null,
    location_quality: "surveyed",
    lon: -70.6,
    lat: -33.4,
    ...overrides,
  };
}

function project(expedientes: Expediente[]): ProjectDetail {
  return {
    id: 7,
    name: "Proyecto de transmisión",
    regions: [{ code: 13, name: "Metropolitana", roman: "XIII" }],
    comunas: [{ cut: "13101", name: "Santiago", region_code: 13 }],
    expedientes,
  };
}

function renderPanel(onOpenProject?: (seiaId: number) => Promise<boolean>) {
  return renderWithQuery(
    <ProjectPanel id={7} onClose={() => undefined} {...(onOpenProject && { onOpenProject })} />
  );
}

describe("ProjectPanel's way to the project's case", () => {
  it("offers «Ver el proyecto» when an expediente has an e-SEIA id, and opens it", async () => {
    getProject.mockResolvedValue(
      project([expediente({ seia_id: null, name: "Otro origen" }), expediente({ seia_id: 321 })])
    );
    const open = vi.fn(() => Promise.resolve(true));
    renderPanel(open);

    fireEvent.click(await screen.findByRole("button", { name: "Ver el proyecto" }));

    expect(open).toHaveBeenCalledWith(321);
    await screen.findByRole("button", { name: "Ver el proyecto" });
    expect(screen.queryByText(/aún no tiene un expediente/)).not.toBeInTheDocument();
  });

  it("works for a sparse DIA with a single expediente too", async () => {
    getProject.mockResolvedValue(
      project([expediente({ seia_id: 55, instrument: "DIA", typology_name: null })])
    );
    const open = vi.fn(() => Promise.resolve(true));
    renderPanel(open);

    fireEvent.click(await screen.findByRole("button", { name: "Ver el proyecto" }));

    expect(open).toHaveBeenCalledWith(55);
  });

  it("hides the button when no expediente has an e-SEIA id", async () => {
    getProject.mockResolvedValue(project([expediente({ seia_id: null })]));
    renderPanel(vi.fn(() => Promise.resolve(true)));

    expect(await screen.findByText("Proyecto de transmisión")).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Ver el proyecto" })).not.toBeInTheDocument();
  });

  it("hides the button when nothing is given to open it with", async () => {
    getProject.mockResolvedValue(project([expediente()]));
    renderPanel();

    expect(await screen.findByText("Proyecto de transmisión")).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Ver el proyecto" })).not.toBeInTheDocument();
  });

  it("says so, instead of navigating, when the project has no case to open", async () => {
    getProject.mockResolvedValue(project([expediente()]));
    renderPanel(vi.fn(() => Promise.resolve(false)));

    fireEvent.click(await screen.findByRole("button", { name: "Ver el proyecto" }));

    expect(
      await screen.findByText("Este proyecto aún no tiene un expediente para revisar aquí.")
    ).toBeInTheDocument();
  });

  it("says so when the case could not be looked up", async () => {
    getProject.mockResolvedValue(project([expediente()]));
    renderPanel(vi.fn(() => Promise.reject(new Error("down"))));

    fireEvent.click(await screen.findByRole("button", { name: "Ver el proyecto" }));

    expect(
      await screen.findByText("No pudimos abrir el proyecto. Inténtalo de nuevo.")
    ).toBeInTheDocument();
  });
});
