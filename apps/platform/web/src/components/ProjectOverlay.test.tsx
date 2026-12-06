import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { ProjectOverlay } from "@/components/ProjectOverlay";
import { OUTCOME_LABELS } from "@/map/outcomes";
import type { Project, ProjectDataset } from "@/map/dataset";
import type * as DatasetModule from "@/map/dataset";

const { loadProjectDataset } = vi.hoisted(() => ({ loadProjectDataset: vi.fn() }));
vi.mock("@/map/dataset", async () => {
  const actual = await vi.importActual<typeof DatasetModule>("@/map/dataset");
  return { ...actual, loadProjectDataset };
});
// deck.gl needs WebGL; the overlay's own calls are not what these tests are about.
vi.mock("@deck.gl/maplibre", () => ({
  MapLibreOverlay: class {
    setProps(): void {
      // the overlay's deck.gl calls are not what these tests are about
    }
  },
}));
const { createProjectLayers } = vi.hoisted(() => ({ createProjectLayers: vi.fn(() => []) }));
vi.mock("@/map/projectLayers", () => ({ createProjectLayers }));

function project(year: number | null, id = 1, status: Project["status"] = "aprobado"): Project {
  return {
    id,
    name: "Gasoducto Gas Andes",
    comuna: "San Bernardo",
    position: [-70.72, -33.56],
    status,
    sector: "Energía",
    instrument: "EIA",
    year,
    locationUnvalidated: false,
  };
}

function dataset(partial: Partial<ProjectDataset> = {}): ProjectDataset {
  return {
    projects: [project(1993), project(2024, 2)],
    scope: "Proyectos con información de localización validada",
    attribution: "Servicio de Evaluación Ambiental, e-SEIA · Superintendencia del Medio Ambiente",
    captured: "2026-12-05",
    locationSuspectCount: 0,
    locationUnvalidatedCount: 0,
    ...partial,
  };
}

/** Just enough map for the overlay: a control to attach, and a zoom to follow. */
function makeMap(zoom = 6.2345) {
  const handlers = new Map<string, ((event: unknown) => void)[]>();
  return {
    zoom,
    addControl: vi.fn(),
    removeControl: vi.fn(),
    getZoom(): number {
      return this.zoom;
    },
    on(type: string, handler: (event: unknown) => void) {
      handlers.set(type, [...(handlers.get(type) ?? []), handler]);
      return this;
    },
    off(type: string, handler: (event: unknown) => void) {
      handlers.set(
        type,
        (handlers.get(type) ?? []).filter((h) => h !== handler)
      );
      return this;
    },
    emit(type: string) {
      for (const handler of [...(handlers.get(type) ?? [])]) handler(undefined);
    },
    listenerCount(type: string): number {
      return (handlers.get(type) ?? []).length;
    },
  };
}

function lastZoomAsked(): number {
  const call = createProjectLayers.mock.calls.at(-1);
  return (call as unknown as [unknown, unknown, number])[2];
}

describe("ProjectOverlay — the three states", () => {
  beforeEach(() => {
    loadProjectDataset.mockReset();
    createProjectLayers.mockClear();
  });

  it("shows a loading state before anything has arrived", () => {
    loadProjectDataset.mockReturnValue(new Promise(() => undefined));
    render(<ProjectOverlay map={makeMap() as never} onSelect={vi.fn()} />);

    expect(screen.getByRole("status")).toHaveTextContent("Cargando");
    expect(screen.queryByTestId("data-source")).not.toBeInTheDocument();
  });

  it("shows an explicit error on a failed fetch, never an empty map", async () => {
    loadProjectDataset.mockRejectedValue(new Error("HTTP 404 loading /map-data/projects.json"));
    render(<ProjectOverlay map={makeMap() as never} onSelect={vi.fn()} />);

    const alert = await screen.findByRole("alert");
    expect(alert).toHaveTextContent("HTTP 404");
    expect(screen.queryByText("0 proyectos")).not.toBeInTheDocument();
  });

  it("keeps the provenance reachable but collapsed, never a loose paragraph in the panel", async () => {
    loadProjectDataset.mockResolvedValue(dataset());
    render(<ProjectOverlay map={makeMap() as never} onSelect={vi.fn()} />);

    const source = await screen.findByTestId("data-source");
    expect(source).toHaveTextContent("Servicio de Evaluación Ambiental");
    expect(source).toHaveTextContent("2026-12-05");
    // Scope, attribution and capture date sit inside one collapsed disclosure at the end of
    // the panel: honest about what the data is, out of the demo's way.
    const disclosure = source.closest("details");
    expect(disclosure).not.toBeNull();
    expect(disclosure).not.toHaveAttribute("open");
    const scope = screen.getByText(/información de localización validada/);
    expect(scope.closest("details")).toBe(disclosure);
  });

  it("shows no click hint: the consulta rides on double-click now", async () => {
    loadProjectDataset.mockResolvedValue(dataset());
    render(<ProjectOverlay map={makeMap() as never} onSelect={vi.fn()} />);

    await screen.findByTestId("data-source");
    expect(screen.queryByText(/Haz clic en un símbolo/)).not.toBeInTheDocument();
  });

  it("discloses how many projects are hidden pending location verification", async () => {
    loadProjectDataset.mockResolvedValue(dataset({ locationSuspectCount: 27 }));
    render(<ProjectOverlay map={makeMap() as never} onSelect={vi.fn()} />);

    expect(
      await screen.findByText(/27 proyectos con ubicación por verificar no se muestran/)
    ).toBeInTheDocument();
  });

  it("says nothing about verification when every location is trusted", async () => {
    loadProjectDataset.mockResolvedValue(dataset());
    render(<ProjectOverlay map={makeMap() as never} onSelect={vi.fn()} />);

    await screen.findByTestId("data-source");
    expect(screen.queryByText(/ubicación por verificar/)).not.toBeInTheDocument();
  });

  it("discloses how many projects are drawn muted because the SEA never validated their location", async () => {
    loadProjectDataset.mockResolvedValue(dataset({ locationUnvalidatedCount: 657 }));
    render(<ProjectOverlay map={makeMap() as never} onSelect={vi.fn()} />);

    expect(
      await screen.findByText(/657 proyectos con ubicación declarada no validada por el SEA/)
    ).toBeInTheDocument();
  });

  it("says nothing about unvalidated locations when the dataset holds none", async () => {
    loadProjectDataset.mockResolvedValue(dataset());
    render(<ProjectOverlay map={makeMap() as never} onSelect={vi.fn()} />);

    await screen.findByTestId("data-source");
    expect(screen.queryByText(/no validada por el SEA/)).not.toBeInTheDocument();
  });

  it("lands the year range on the span of whatever loaded", async () => {
    loadProjectDataset.mockResolvedValue(dataset());
    render(<ProjectOverlay map={makeMap() as never} onSelect={vi.fn()} />);

    await waitFor(() => {
      expect(screen.getByRole("slider", { name: /desde/i })).toHaveValue("1993");
    });
    expect(screen.getByRole("slider", { name: /hasta/i })).toHaveValue("2024");
  });
});

describe("ProjectOverlay — following the camera", () => {
  beforeEach(() => {
    loadProjectDataset.mockReset();
    loadProjectDataset.mockResolvedValue(dataset());
    createProjectLayers.mockClear();
  });

  it("asks for the layers at the zoom the camera is already on", async () => {
    render(<ProjectOverlay map={makeMap(6.2345) as never} onSelect={vi.fn()} />);

    // Rounded to a half step: the grid only changes when the picture would.
    await waitFor(() => {
      expect(lastZoomAsked()).toBe(6);
    });
  });

  it("re-reads the zoom when the camera moves", async () => {
    const map = makeMap(4);
    render(<ProjectOverlay map={map as never} onSelect={vi.fn()} />);
    await waitFor(() => {
      expect(lastZoomAsked()).toBe(4);
    });

    map.zoom = 11.2;
    map.emit("zoom");

    await waitFor(() => {
      expect(lastZoomAsked()).toBe(11);
    });
  });

  it("stops listening when it goes away", async () => {
    const map = makeMap();
    const { unmount } = render(<ProjectOverlay map={map as never} onSelect={vi.fn()} />);
    await waitFor(() => {
      expect(map.listenerCount("zoom")).toBe(1);
    });

    unmount();

    expect(map.listenerCount("zoom")).toBe(0);
  });
});

describe("ProjectOverlay — narrowing the set", () => {
  beforeEach(() => {
    loadProjectDataset.mockReset();
    createProjectLayers.mockClear();
  });

  it("counts what is drawn, and the count follows the filters", async () => {
    loadProjectDataset.mockResolvedValue(
      dataset({ projects: [project(2000, 1, "aprobado"), project(2001, 2, "no_aprobado")] })
    );
    render(<ProjectOverlay map={makeMap() as never} onSelect={vi.fn()} />);
    expect(await screen.findByText("2 proyectos")).toBeInTheDocument();

    fireEvent.click(screen.getByRole("checkbox", { name: OUTCOME_LABELS.aprobado }));

    expect(await screen.findByText("1 proyecto")).toBeInTheDocument();
  });

  it("says the filters left nothing, instead of showing a blank map", async () => {
    loadProjectDataset.mockResolvedValue(dataset({ projects: [project(2000, 1, "aprobado")] }));
    render(<ProjectOverlay map={makeMap() as never} onSelect={vi.fn()} />);
    await screen.findByText("1 proyecto");

    fireEvent.click(screen.getByRole("checkbox", { name: OUTCOME_LABELS.aprobado }));

    expect(await screen.findByRole("status")).toHaveTextContent(
      "Ningún proyecto cumple estos filtros"
    );
  });

  it("drops the projects outside the chosen years", async () => {
    loadProjectDataset.mockResolvedValue(dataset({ projects: [project(1993), project(2024, 2)] }));
    render(<ProjectOverlay map={makeMap() as never} onSelect={vi.fn()} />);
    await screen.findByText("2 proyectos");

    fireEvent.change(screen.getByRole("slider", { name: /desde/i }), { target: { value: "2000" } });

    expect(await screen.findByText("1 proyecto")).toBeInTheDocument();
  });

  it("keeps projects with no known year by default", async () => {
    loadProjectDataset.mockResolvedValue(
      dataset({ projects: [project(null, 1), project(2020, 2)] })
    );
    render(<ProjectOverlay map={makeMap() as never} onSelect={vi.fn()} />);

    expect(await screen.findByText("2 proyectos")).toBeInTheDocument();
    expect(screen.getByRole("checkbox", { name: /sin año conocido/i })).toBeChecked();
  });

  it("drops projects with no known year once the reader excludes them", async () => {
    loadProjectDataset.mockResolvedValue(
      dataset({ projects: [project(null, 1), project(2020, 2)] })
    );
    render(<ProjectOverlay map={makeMap() as never} onSelect={vi.fn()} />);
    await screen.findByText("2 proyectos");

    fireEvent.click(screen.getByRole("checkbox", { name: /sin año conocido/i }));

    expect(await screen.findByText("1 proyecto")).toBeInTheDocument();
  });
});
