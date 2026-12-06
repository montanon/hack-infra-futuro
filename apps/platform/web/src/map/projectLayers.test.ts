import { describe, expect, it, vi } from "vitest";

import { HexagonLayer } from "@deck.gl/aggregation-layers";
import type { PickingInfo } from "@deck.gl/core";
import { ScatterplotLayer } from "@deck.gl/layers";

import { cellSizeDegrees, clusterProjects } from "@/map/clusters";
import type { ProjectCluster } from "@/map/clusters";
import { OUTCOME_COLORS, OUTCOMES } from "@/map/outcomes";
import {
  HOVER_GROW_PIXELS,
  MAX_CLUSTER_RADIUS_PIXELS,
  POINT_RADIUS_PIXELS,
  POINT_ZOOM,
  STROKE_ZOOM,
  clusterRadiusPixels,
  createProjectLayers,
  hexagonRadiusMetres,
  hoverKeyOf,
  pointRadiusPixels,
} from "@/map/projectLayers";
import type { ProjectSelection } from "@/map/projectLayers";
import type { Project } from "@/map/dataset";

/** A deterministic grid of fixture projects, spread apart in pseudo-random-looking steps. */
function generateProjects(count: number, seed: number): Project[] {
  const projects: Project[] = [];
  for (let i = 0; i < count; i += 1) {
    const t = (i * 97 + seed) % 360;
    projects.push({
      id: i + 1,
      name: `Proyecto ${String(i + 1)}`,
      comuna: "Cerrillos",
      position: [-70.7 + (t % 10) - 5, -33.5 + ((t * 3) % 10) - 5],
      status: OUTCOMES[i % OUTCOMES.length]!,
      sector: "Energía",
      instrument: i % 2 === 0 ? "DIA" : "EIA",
      year: 2020,
      locationUnvalidated: false,
    });
  }
  return projects;
}

const projects = generateProjects(30, 99);

/** A zoom where individual projects are drawn, and one where they are aggregated. */
const CLOSE = POINT_ZOOM;
const FAR = 4;

function pickInfoFor(object: unknown): PickingInfo {
  return {
    color: null,
    layer: null,
    index: 0,
    picked: true,
    x: 0,
    y: 0,
    pixelRatio: 1,
    object,
  };
}

/**
 * The scatterplot's props as plain values. deck.gl types its accessors against the layer's
 * data type, which a test that drives several data types cannot satisfy; reading them as
 * `unknown` keeps the assertions about real props without an `any` anywhere.
 */
function scatterplotProps(layers: unknown[]): Record<string, unknown> {
  const layer = layers[0];
  if (!(layer instanceof ScatterplotLayer)) throw new Error("expected scatterplot");
  return layer.props as Record<string, unknown>;
}

function accessor(value: unknown): (object: unknown, info: { index: number }) => unknown {
  if (typeof value !== "function") throw new Error("expected an accessor function");
  return value as (object: unknown, info: { index: number }) => unknown;
}

function clickHandler(value: unknown): (info: PickingInfo) => void {
  if (typeof value !== "function") throw new Error("expected an onClick handler");
  return value as (info: PickingInfo) => void;
}

function clustersOf(props: Record<string, unknown>): ProjectCluster[] {
  return props.data as ProjectCluster[];
}

describe("createProjectLayers — zoomed in on the projects", () => {
  it("draws the projects themselves, pickable, once the camera is close", () => {
    const layers = createProjectLayers(projects, "points", CLOSE);
    expect(layers).toHaveLength(1);
    const props = scatterplotProps(layers);
    expect(props.data).toBe(projects);
    expect(props.pickable).toBe(true);
  });

  it("sizes a project in screen pixels, so it never swells into a blob", () => {
    const props = scatterplotProps(createProjectLayers(projects, "points", CLOSE));
    expect(props.radiusUnits).toBe("pixels");
    expect(accessor(props.getRadius)(projects[0], { index: 0 })).toBe(pointRadiusPixels(CLOSE));
  });

  it("draws a project bigger at city zoom than where points first appear, capped (HIF-183)", () => {
    expect(pointRadiusPixels(POINT_ZOOM)).toBeGreaterThan(POINT_RADIUS_PIXELS);
    const city = scatterplotProps(createProjectLayers(projects, "points", 14));
    expect(accessor(city.getRadius)(projects[0], { index: 0 })).toBeGreaterThan(
      pointRadiusPixels(POINT_ZOOM)
    );
    // Capped: at street zoom a dot must not swallow its neighbours.
    expect(pointRadiusPixels(22)).toBe(pointRadiusPixels(16));
  });

  it("grows the hovered project, and only that one, with a transition (HIF-183)", () => {
    const [first, second] = [projects[0]!, projects[1]!];
    const hovered = hoverKeyOf(first);
    const props = scatterplotProps(createProjectLayers(projects, "points", CLOSE, { hovered }));
    const radius = accessor(props.getRadius);
    expect(radius(first, { index: 0 })).toBe(pointRadiusPixels(CLOSE) + HOVER_GROW_PIXELS);
    expect(radius(second, { index: 1 })).toBe(pointRadiusPixels(CLOSE));
    // deck.gl recomputes the radius only when a trigger changes, and animates the change.
    expect(props.updateTriggers).toMatchObject({ getRadius: [CLOSE, hovered] });
    expect(props.transitions).toHaveProperty("getRadius");
  });

  it("hands deck.gl the same data on a hover change, so it does not re-upload every point", () => {
    const mixed: Project[] = [...projects, { ...projects[0]!, id: 777, locationUnvalidated: true }];
    for (const zoom of [CLOSE, FAR]) {
      const before = createProjectLayers(mixed, "points", zoom, { hovered: null });
      const after = createProjectLayers(mixed, "points", zoom, {
        hovered: hoverKeyOf(projects[1]),
      });
      before.forEach((layer, i) => {
        expect(after[i]?.props.data).toBe(layer.props.data);
      });
    }
  });

  it("gives every pickable symbol a stable hover key, and nothing else one", () => {
    const project = projects[0]!;
    expect(hoverKeyOf(project)).toBe(`project:${String(project.id)}`);
    const neighbour: Project = {
      ...project,
      id: 2,
      position: [project.position[0] + 0.001, project.position[1]],
    };
    const [cluster] = clusterProjects([project, neighbour], FAR);
    expect(hoverKeyOf(cluster)).toMatch(/^cluster:/);
    // A cell holding one project is that project, so hovering it grows the same symbol.
    const [single] = clusterProjects([project], FAR);
    expect(hoverKeyOf(single)).toBe(hoverKeyOf(project));
    expect(hoverKeyOf(null)).toBeNull();
    expect(hoverKeyOf({ count: 3, points: [] })).toBeNull();
  });

  it("colors every project by its status", () => {
    const props = scatterplotProps(createProjectLayers(projects, "points", CLOSE));
    const getFillColor = accessor(props.getFillColor);
    for (const status of OUTCOMES) {
      const project: Project = { ...projects[0]!, status };
      expect(getFillColor(project, { index: 0 })).toEqual(OUTCOME_COLORS[status]);
    }
  });

  it("emits the clicked project as a project selection", () => {
    const onSelect = vi.fn<(s: ProjectSelection) => void>();
    const props = scatterplotProps(createProjectLayers(projects, "points", CLOSE, { onSelect }));
    const project = projects[0]!;
    clickHandler(props.onClick)(pickInfoFor(project));
    expect(onSelect).toHaveBeenCalledWith({ kind: "project", project });
  });
});

describe("createProjectLayers — pulled back from the projects", () => {
  it("aggregates them into fewer symbols than there are projects", () => {
    const data = clustersOf(scatterplotProps(createProjectLayers(projects, "points", FAR)));
    expect(data.length).toBeLessThan(projects.length);
    expect(data.reduce((sum, cluster) => sum + cluster.count, 0)).toBe(projects.length);
  });

  it("sizes a symbol by how many projects it stands for", () => {
    expect(clusterRadiusPixels(1)).toBe(POINT_RADIUS_PIXELS);
    expect(clusterRadiusPixels(10)).toBeGreaterThan(clusterRadiusPixels(2));
    // Capped, or a busy cell would cover the ground it is reporting on.
    expect(clusterRadiusPixels(5000)).toBe(MAX_CLUSTER_RADIUS_PIXELS);
  });

  it("colors a symbol by the outcome most of its projects reached", () => {
    const cell = cellSizeDegrees(FAR);
    const base = projects[0]!;
    const crowd: Project[] = [
      { ...base, id: 1, status: "no_aprobado", position: [-70.7, -33.5] },
      { ...base, id: 2, status: "no_aprobado", position: [-70.7 + cell / 10, -33.5] },
      { ...base, id: 3, status: "aprobado", position: [-70.7 + cell / 9, -33.5] },
    ];
    const props = scatterplotProps(createProjectLayers(crowd, "points", FAR));
    const cluster = clustersOf(props)[0]!;

    expect(accessor(props.getFillColor)(cluster, { index: 0 })).toEqual(OUTCOME_COLORS.no_aprobado);
  });

  it("opens the cluster card, with its projects, when an aggregate is clicked", () => {
    const onSelect = vi.fn<(s: ProjectSelection) => void>();
    const cell = cellSizeDegrees(FAR);
    const base = projects[0]!;
    const crowd: Project[] = [
      { ...base, id: 1, position: [-70.7, -33.5] },
      { ...base, id: 2, position: [-70.7 + cell / 10, -33.5] },
    ];
    const props = scatterplotProps(createProjectLayers(crowd, "points", FAR, { onSelect }));
    const cluster = clustersOf(props)[0]!;

    clickHandler(props.onClick)(pickInfoFor(cluster));

    expect(onSelect).toHaveBeenCalledWith({ kind: "cluster", count: 2, projects: crowd });
  });

  it("grows the hovered aggregate (HIF-183)", () => {
    const props = scatterplotProps(createProjectLayers(projects, "points", FAR));
    const cluster = clustersOf(props)[0]!;
    const plain = accessor(props.getRadius)(cluster, { index: 0 }) as number;
    const hovered = scatterplotProps(
      createProjectLayers(projects, "points", FAR, { hovered: hoverKeyOf(cluster) })
    );
    expect(accessor(hovered.getRadius)(cluster, { index: 0 })).toBe(plain + HOVER_GROW_PIXELS);
  });

  it("opens the project card when the aggregate turns out to be one project", () => {
    const onSelect = vi.fn<(s: ProjectSelection) => void>();
    const only = projects[0]!;
    const props = scatterplotProps(createProjectLayers([only], "points", FAR, { onSelect }));
    const cluster = clustersOf(props)[0]!;

    clickHandler(props.onClick)(pickInfoFor(cluster));

    expect(onSelect).toHaveBeenCalledWith({ kind: "project", project: only });
  });
});

describe("createProjectLayers — the outline that was the noise", () => {
  it("leaves the outline off while the symbols are small", () => {
    expect(scatterplotProps(createProjectLayers(projects, "points", FAR)).stroked).toBe(false);
    const justBelow = createProjectLayers(projects, "points", STROKE_ZOOM - 0.1);
    expect(scatterplotProps(justBelow).stroked).toBe(false);
  });

  it("draws it once a symbol is big enough for an outline to mean something", () => {
    const atThreshold = createProjectLayers(projects, "points", STROKE_ZOOM);
    expect(scatterplotProps(atThreshold).stroked).toBe(true);
  });
});

describe("createProjectLayers — density mode", () => {
  it("returns a CPU-aggregated HexagonLayer so picks carry their points", () => {
    const layers = createProjectLayers(projects, "density", FAR);
    expect(layers).toHaveLength(1);
    const layer = layers[0];
    if (!(layer instanceof HexagonLayer)) throw new Error("expected hexagon layer");
    expect(layer.props.data).toBe(projects);
    expect(layer.props.gpuAggregation).toBe(false);
  });

  it("shrinks its hexagons as the camera comes in, instead of one fixed radius", () => {
    const far = createProjectLayers(projects, "density", 4)[0];
    const close = createProjectLayers(projects, "density", 8)[0];
    if (!(far instanceof HexagonLayer) || !(close instanceof HexagonLayer)) {
      throw new Error("expected hexagon layers");
    }
    expect(close.props.radius).toBeLessThan(far.props.radius);
    expect(far.props.radius).toBe(hexagonRadiusMetres(4));
  });

  it("emits the clicked hexagon as a cluster selection", () => {
    const onSelect = vi.fn<(s: ProjectSelection) => void>();
    const layer = createProjectLayers(projects, "density", FAR, { onSelect })[0];
    if (!(layer instanceof HexagonLayer)) throw new Error("expected hexagon layer");
    const bin = { count: 2, points: [projects[0], projects[1]] };
    layer.props.onClick(pickInfoFor(bin), {} as never);
    expect(onSelect).toHaveBeenCalledWith({
      kind: "cluster",
      count: 2,
      projects: [projects[0], projects[1]],
    });
  });
});

describe("createProjectLayers — unvalidated projects, never the same visual weight (HIF-167)", () => {
  const validated = projects[0]!;
  const unvalidated: Project = {
    ...validated,
    id: 900001,
    name: "Solo Kernel",
    locationUnvalidated: true,
  };
  const mixed = [validated, unvalidated];

  function layerById(layers: unknown[], id: string): Record<string, unknown> {
    for (const layer of layers) {
      if (!(layer instanceof ScatterplotLayer)) continue;
      const props = layer.props as Record<string, unknown>;
      if (props.id === id) return props;
    }
    throw new Error(`no scatterplot layer with id ${id}`);
  }

  it("draws them in their own muted layer, never inside the validated symbols", () => {
    const layers = createProjectLayers(mixed, "points", CLOSE);
    expect(layers).toHaveLength(2);
    const muted = layerById(layers, "projects-unvalidated");
    expect(muted.data).toEqual([unvalidated]);
    const main = layerById(layers, "projects-points");
    expect(main.data).toEqual([validated]);
  });

  it("attenuates them: smaller, translucent, while validated projects keep full ink", () => {
    const layers = createProjectLayers(mixed, "points", CLOSE);
    const muted = layerById(layers, "projects-unvalidated");
    const main = layerById(layers, "projects-points");
    expect(accessor(muted.getRadius)(unvalidated, { index: 0 })).toBeLessThan(
      accessor(main.getRadius)(validated, { index: 0 }) as number
    );
    const alpha = (accessor(muted.getFillColor)(unvalidated, { index: 0 }) as number[])[3];
    expect(alpha).toBeLessThan(255 / 2);
  });

  it("keeps them out of the cluster counts when the camera is far", () => {
    const layers = createProjectLayers(mixed, "points", FAR);
    const clusters = clustersOf(layerById(layers, "projects-clusters"));
    const clustered = clusters.reduce((sum, cluster) => sum + cluster.count, 0);
    expect(clustered).toBe(1); // only the validated project is aggregated
    expect(layerById(layers, "projects-unvalidated").data).toEqual([unvalidated]);
  });

  it("keeps them out of the density hexagons", () => {
    const layers = createProjectLayers(mixed, "density", FAR);
    const hex = layers.find((l) => l instanceof HexagonLayer);
    if (!(hex instanceof HexagonLayer)) throw new Error("expected hexagon layer");
    expect(hex.props.data).toEqual([validated]);
    expect(layerById(layers, "projects-unvalidated").data).toEqual([unvalidated]);
  });

  it("lets the reader open the card of an unvalidated project — the caveat is in the card", () => {
    const onSelect = vi.fn<(s: ProjectSelection) => void>();
    const muted = layerById(
      createProjectLayers(mixed, "points", CLOSE, { onSelect }),
      "projects-unvalidated"
    );
    expect(muted.pickable).toBe(true);
    clickHandler(muted.onClick)(pickInfoFor(unvalidated));
    expect(onSelect).toHaveBeenCalledWith({ kind: "project", project: unvalidated });
  });

  it("draws no extra layer when everything is validated", () => {
    expect(createProjectLayers(projects, "points", CLOSE)).toHaveLength(1);
    expect(createProjectLayers(projects, "density", FAR)).toHaveLength(1);
  });
});

describe("the grid the aggregation uses", () => {
  it("keeps the symbols the same distance apart however far out the camera is", () => {
    // The point of the fix: at zoom 4 and zoom 6 a crowd becomes a comparable number of
    // symbols, instead of 28,605 circles merging into a mass at the lower zoom.
    const far = clusterProjects(projects, 4).length;
    const nearer = clusterProjects(projects, 6).length;
    expect(far).toBeLessThanOrEqual(nearer);
  });
});
