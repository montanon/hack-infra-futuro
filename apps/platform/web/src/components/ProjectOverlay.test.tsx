import { act, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { ProjectOverlay, type ProjectsState } from "@/components/ProjectOverlay";
import { OUTCOME_LABELS } from "@/map/outcomes";
import type { Project } from "@/map/project";
import { PICKING_RADIUS_PIXELS, pointRadiusPixels } from "@/map/projectLayers";
import type * as LayersModule from "@/map/projectLayers";

// deck.gl needs WebGL; the stub only records the props the overlay was built with.
const { overlayProps } = vi.hoisted(() => ({ overlayProps: [] as Record<string, unknown>[] }));
vi.mock("@deck.gl/maplibre", () => ({
  MapLibreOverlay: class {
    constructor(props: Record<string, unknown>) {
      overlayProps.push(props);
    }
    setProps(): void {
      // the layers it is handed are asserted through createProjectLayers
    }
  },
}));
const { createProjectLayers } = vi.hoisted(() => ({ createProjectLayers: vi.fn(() => []) }));
vi.mock("@/map/projectLayers", async () => {
  const actual = await vi.importActual<typeof LayersModule>("@/map/projectLayers");
  return { ...actual, createProjectLayers };
});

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
    seiaId: id,
  };
}

function loaded(
  projects: Project[] = [project(1993), project(2024, 2)],
  truncated = false,
  offshore = 0
): ProjectsState {
  return { kind: "loaded", projects, truncated, offshore };
}

/** Just enough map for the overlay: a control to attach, and a zoom to follow. */
function makeMap(zoom = 6.2345) {
  const handlers = new Map<string, ((event: unknown) => void)[]>();
  const canvas = document.createElement("canvas");
  return {
    zoom,
    getCanvas: () => canvas,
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

describe("ProjectOverlay — the states of the projects API", () => {
  beforeEach(() => {
    createProjectLayers.mockClear();
  });

  it("shows a loading state before anything has arrived", () => {
    render(
      <ProjectOverlay map={makeMap() as never} projects={{ kind: "loading" }} onSelect={vi.fn()} />
    );

    expect(screen.getByRole("status")).toHaveTextContent("Cargando");
    expect(screen.queryByTestId("data-source")).not.toBeInTheDocument();
  });

  it("shows an explicit error when the API is down, never an empty map", () => {
    render(
      <ProjectOverlay
        map={makeMap() as never}
        projects={{ kind: "error", message: "No se pudieron cargar los proyectos del mapa." }}
        onSelect={vi.fn()}
      />
    );

    expect(screen.getByRole("alert")).toHaveTextContent("No se pudieron cargar");
    expect(screen.queryByText("0 proyectos")).not.toBeInTheDocument();
  });

  it("says there is nothing located yet, instead of drawing a blank map with filters", () => {
    render(<ProjectOverlay map={makeMap() as never} projects={loaded([])} onSelect={vi.fn()} />);

    expect(screen.getByRole("status")).toHaveTextContent("Aún no hay proyectos con ubicación");
    expect(screen.queryByRole("group", { name: "Vista del mapa" })).not.toBeInTheDocument();
  });

  it("keeps the provenance reachable but collapsed, never a loose paragraph in the panel", () => {
    render(<ProjectOverlay map={makeMap() as never} projects={loaded()} onSelect={vi.fn()} />);

    const source = screen.getByTestId("data-source");
    // Scope and attribution sit inside one collapsed disclosure at the end of the panel:
    // honest about what the data is, out of the demo's way.
    const disclosure = source.closest("details");
    expect(disclosure).not.toBeNull();
    expect(disclosure).not.toHaveAttribute("open");
    const scope = screen.getByText(/Proyectos del SEIA con ubicación levantada/);
    expect(scope.closest("details")).toBe(disclosure);
  });

  it("shows no click hint: the consulta rides on double-click now", () => {
    render(<ProjectOverlay map={makeMap() as never} projects={loaded()} onSelect={vi.fn()} />);

    expect(screen.getByTestId("data-source")).toBeInTheDocument();
    expect(screen.queryByText(/Haz clic en un símbolo/)).not.toBeInTheDocument();
  });

  it("says where the projects come from once they have loaded", () => {
    render(<ProjectOverlay map={makeMap() as never} projects={loaded()} onSelect={vi.fn()} />);

    expect(screen.getByTestId("data-source")).toHaveTextContent("Servicio de Evaluación Ambiental");
    expect(screen.queryByText(/solo una parte/)).not.toBeInTheDocument();
  });

  it("says so when the API's limit cut the set", () => {
    render(
      <ProjectOverlay
        map={makeMap() as never}
        projects={loaded(undefined, true)}
        onSelect={vi.fn()}
      />
    );

    expect(screen.getByText(/Se muestra solo una parte de los proyectos/)).toBeInTheDocument();
  });

  it("discloses how many points at sea it leaves off the map", () => {
    render(
      <ProjectOverlay
        map={makeMap() as never}
        projects={loaded(undefined, false, 18)}
        onSelect={vi.fn()}
      />
    );

    expect(
      screen.getByText("18 proyectos con ubicación por verificar no se muestran.")
    ).toBeInTheDocument();
  });

  it("says nothing about verification when every point is on the territory", () => {
    render(<ProjectOverlay map={makeMap() as never} projects={loaded()} onSelect={vi.fn()} />);

    expect(screen.queryByText(/ubicación por verificar/)).not.toBeInTheDocument();
  });

  it("lands the year range on the span of whatever loaded", async () => {
    render(<ProjectOverlay map={makeMap() as never} projects={loaded()} onSelect={vi.fn()} />);

    await waitFor(() => {
      expect(screen.getByRole("slider", { name: /desde/i })).toHaveValue("1993");
    });
    expect(screen.getByRole("slider", { name: /hasta/i })).toHaveValue("2024");
  });
});

/** The hover handler the overlay gave deck.gl, as deck.gl would call it. */
function lastOnHover(): (info: { object?: unknown; picked: boolean }) => void {
  const hover = overlayProps.at(-1)?.onHover;
  if (typeof hover !== "function") throw new Error("the overlay was built without onHover");
  return hover as (info: { object?: unknown; picked: boolean }) => void;
}

function lastHoveredAsked(): unknown {
  const call = createProjectLayers.mock.calls.at(-1);
  return (call as unknown as [unknown, unknown, unknown, { hovered?: unknown }])[3].hovered;
}

describe("ProjectOverlay — easy to hit (HIF-183)", () => {
  beforeEach(() => {
    createProjectLayers.mockClear();
    overlayProps.length = 0;
  });

  it("picks within a tolerance wider than the drawn dot", () => {
    render(<ProjectOverlay map={makeMap() as never} projects={loaded()} onSelect={vi.fn()} />);

    const radius = overlayProps.at(-1)?.pickingRadius;
    expect(radius).toBeGreaterThanOrEqual(6);
    expect(radius).toBe(PICKING_RADIUS_PIXELS);
    // The click area reaches past the edge of the dot at the zoom points first appear.
    expect(PICKING_RADIUS_PIXELS).toBeGreaterThan(pointRadiusPixels(11));
  });

  it("shows a pointer over a clickable symbol and gives the map its cursor back after", async () => {
    const map = makeMap(11);
    render(<ProjectOverlay map={map as never} projects={loaded()} onSelect={vi.fn()} />);
    await screen.findByTestId("data-source");

    act(() => {
      lastOnHover()({ object: project(2000, 7), picked: true });
    });
    expect(map.getCanvas().style.cursor).toBe("pointer");

    act(() => {
      lastOnHover()({ object: undefined, picked: false });
    });
    expect(map.getCanvas().style.cursor).toBe("");
  });

  it("asks for the hovered symbol to be drawn bigger, and lets it go on leave", async () => {
    const map = makeMap(11);
    render(<ProjectOverlay map={map as never} projects={loaded()} onSelect={vi.fn()} />);
    await screen.findByTestId("data-source");

    act(() => {
      lastOnHover()({ object: project(2000, 7), picked: true });
    });
    await waitFor(() => {
      expect(lastHoveredAsked()).toBe("project:7");
    });

    act(() => {
      lastOnHover()({ object: undefined, picked: false });
    });
    await waitFor(() => {
      expect(lastHoveredAsked()).toBeNull();
    });
  });
});

describe("ProjectOverlay — following the camera", () => {
  beforeEach(() => {
    createProjectLayers.mockClear();
  });

  it("asks for the layers at the zoom the camera is already on", async () => {
    render(
      <ProjectOverlay map={makeMap(6.2345) as never} projects={loaded()} onSelect={vi.fn()} />
    );

    // Snapped to its zoom band: the grid only changes when the picture would.
    await waitFor(() => {
      expect(lastZoomAsked()).toBe(6);
    });
  });

  it("re-reads the zoom when the camera moves", async () => {
    const map = makeMap(4);
    render(<ProjectOverlay map={map as never} projects={loaded()} onSelect={vi.fn()} />);
    await waitFor(() => {
      expect(lastZoomAsked()).toBe(3);
    });

    map.zoom = 11.2;
    map.emit("zoom");

    await waitFor(() => {
      expect(lastZoomAsked()).toBe(10.5);
    });
  });

  it("stops listening when it goes away", async () => {
    const map = makeMap();
    const { unmount } = render(
      <ProjectOverlay map={map as never} projects={loaded()} onSelect={vi.fn()} />
    );
    await waitFor(() => {
      expect(map.listenerCount("zoom")).toBe(1);
    });

    unmount();

    expect(map.listenerCount("zoom")).toBe(0);
  });
});

describe("ProjectOverlay — narrowing the set", () => {
  beforeEach(() => {
    createProjectLayers.mockClear();
  });

  it("counts what is drawn, and the count follows the filters", async () => {
    render(
      <ProjectOverlay
        map={makeMap() as never}
        projects={loaded([project(2000, 1, "aprobado"), project(2001, 2, "no_aprobado")])}
        onSelect={vi.fn()}
      />
    );
    expect(await screen.findByText("2 proyectos")).toBeInTheDocument();

    fireEvent.click(screen.getByRole("checkbox", { name: OUTCOME_LABELS.aprobado }));

    expect(await screen.findByText("1 proyecto")).toBeInTheDocument();
  });

  it("says the filters left nothing, instead of showing a blank map", async () => {
    render(
      <ProjectOverlay
        map={makeMap() as never}
        projects={loaded([project(2000, 1, "aprobado")])}
        onSelect={vi.fn()}
      />
    );
    await screen.findByText("1 proyecto");

    fireEvent.click(screen.getByRole("checkbox", { name: OUTCOME_LABELS.aprobado }));

    expect(await screen.findByRole("status")).toHaveTextContent(
      "Ningún proyecto cumple estos filtros"
    );
  });

  it("drops the projects outside the chosen years", async () => {
    render(
      <ProjectOverlay
        map={makeMap() as never}
        projects={loaded([project(1993), project(2024, 2)])}
        onSelect={vi.fn()}
      />
    );
    await screen.findByText("2 proyectos");

    fireEvent.change(screen.getByRole("slider", { name: /desde/i }), { target: { value: "2000" } });

    expect(await screen.findByText("1 proyecto")).toBeInTheDocument();
  });

  it("keeps projects with no known year by default", async () => {
    render(
      <ProjectOverlay
        map={makeMap() as never}
        projects={loaded([project(null, 1), project(2020, 2)])}
        onSelect={vi.fn()}
      />
    );

    expect(await screen.findByText("2 proyectos")).toBeInTheDocument();
    expect(screen.getByRole("checkbox", { name: /sin año conocido/i })).toBeChecked();
  });

  it("drops projects with no known year once the reader excludes them", async () => {
    render(
      <ProjectOverlay
        map={makeMap() as never}
        projects={loaded([project(null, 1), project(2020, 2)])}
        onSelect={vi.fn()}
      />
    );
    await screen.findByText("2 proyectos");

    fireEvent.click(screen.getByRole("checkbox", { name: /sin año conocido/i }));

    expect(await screen.findByText("1 proyecto")).toBeInTheDocument();
  });
});
