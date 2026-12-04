import { render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { ProjectOverlay } from "@/components/ProjectOverlay";
import type { Project } from "@/map/seed";
import type * as ProjectSourceModule from "@/map/projectSource";
import type { ProjectDataset } from "@/map/projectSource";

const { loadProjects } = vi.hoisted(() => ({ loadProjects: vi.fn() }));
vi.mock("@/map/projectSource", async () => {
  const actual = await vi.importActual<typeof ProjectSourceModule>("@/map/projectSource");
  return { ...actual, loadProjects };
});
// deck.gl needs WebGL; the overlay's own calls are not what these tests are about.
vi.mock("@deck.gl/maplibre", () => ({
  MapLibreOverlay: class {
    setProps(): void {
      // the overlay's deck.gl calls are not what these tests are about
    }
  },
}));
vi.mock("@/map/projectLayers", () => ({ createProjectLayers: () => [] }));

function project(year: number, id = 1): Project {
  return {
    id,
    name: "Gasoducto Gas Andes",
    comuna: "San Bernardo",
    position: [-70.72, -33.56],
    status: "Aprobado",
    sector: "Energía",
    presentation: "EIA",
    year,
  };
}

function dataset(partial: Partial<ProjectDataset>): ProjectDataset {
  return {
    projects: [project(1993), project(2024, 2)],
    origin: "seia",
    attribution: "Real SEIA projects, Servicio de Evaluación Ambiental · captured 2026-12-04",
    captured: "2026-12-04",
    ...partial,
  };
}

const fakeMap = { addControl: vi.fn(), removeControl: vi.fn() } as never;

describe("ProjectOverlay", () => {
  beforeEach(() => {
    loadProjects.mockReset();
  });

  it("says the projects are real, and when they were captured", async () => {
    loadProjects.mockResolvedValue(dataset({}));
    render(<ProjectOverlay map={fakeMap} onSelect={vi.fn()} />);

    const source = await screen.findByTestId("data-source");
    expect(source).toHaveTextContent("Servicio de Evaluación Ambiental");
    expect(source).toHaveTextContent("2026-12-04");
    expect(source.className).not.toContain("is-simulated");
  });

  it("marks generated projects as simulated, so no invented figure reads as a fact", async () => {
    loadProjects.mockResolvedValue(
      dataset({ origin: "simulated", attribution: "Simulated data — …", captured: undefined })
    );
    render(<ProjectOverlay map={fakeMap} onSelect={vi.fn()} />);

    // AGENTS.md rule 10: facts come from a source; anything else is labelled.
    const source = await screen.findByTestId("data-source");
    expect(source.className).toContain("is-simulated");
    expect(source).toHaveTextContent("Simulated");
  });

  it("shows no claim about the source until something has loaded", () => {
    loadProjects.mockReturnValue(new Promise(() => undefined));
    render(<ProjectOverlay map={fakeMap} onSelect={vi.fn()} />);

    expect(screen.queryByTestId("data-source")).not.toBeInTheDocument();
    // And the slider is not showing ±Infinity while it waits.
    expect(screen.getByRole("slider")).toHaveAttribute("max", String(new Date().getFullYear()));
  });

  it("lands the year filter on the newest year of whatever loaded", async () => {
    loadProjects.mockResolvedValue(dataset({}));
    render(<ProjectOverlay map={fakeMap} onSelect={vi.fn()} />);

    await waitFor(() => {
      expect(screen.getByRole("slider")).toHaveValue("2024");
    });
    expect(screen.getByRole("slider")).toHaveAttribute("min", "1993");
  });
});
