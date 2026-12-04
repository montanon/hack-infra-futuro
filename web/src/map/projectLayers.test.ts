import { describe, expect, it, vi } from "vitest";

import { HexagonLayer } from "@deck.gl/aggregation-layers";
import type { PickingInfo } from "@deck.gl/core";
import { ScatterplotLayer } from "@deck.gl/layers";

import { createProjectLayers, STATUS_COLORS } from "@/map/projectLayers";
import type { ProjectSelection } from "@/map/projectLayers";
import { generateProjects } from "@/map/seed";
import type { Project, ProjectStatus } from "@/map/seed";

const projects = generateProjects(30, 99);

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

describe("createProjectLayers — points mode", () => {
  it("returns a pickable ScatterplotLayer over the given projects", () => {
    const layers = createProjectLayers(projects, "points");
    expect(layers).toHaveLength(1);
    const layer = layers[0];
    if (!(layer instanceof ScatterplotLayer)) throw new Error("expected scatterplot");
    expect(layer.props.data).toBe(projects);
    expect(layer.props.pickable).toBe(true);
  });

  it("colors every project by its status", () => {
    const layer = createProjectLayers(projects, "points")[0];
    if (!(layer instanceof ScatterplotLayer)) throw new Error("expected scatterplot");
    const getFillColor = layer.props.getFillColor;
    expect(typeof getFillColor).toBe("function");
    if (typeof getFillColor !== "function") return;
    const context = { index: 0, data: projects, target: [] };
    const statuses = Object.keys(STATUS_COLORS) as ProjectStatus[];
    for (const status of statuses) {
      const project: Project = { ...projects[0]!, status };
      expect(getFillColor(project, context)).toEqual(STATUS_COLORS[status]);
    }
  });

  it("emits the clicked project as a project selection", () => {
    const onSelect = vi.fn<(s: ProjectSelection) => void>();
    const layer = createProjectLayers(projects, "points", { onSelect })[0];
    if (!(layer instanceof ScatterplotLayer)) throw new Error("expected scatterplot");
    const project = projects[0]!;
    layer.props.onClick?.(pickInfoFor(project), {} as never);
    expect(onSelect).toHaveBeenCalledWith({ kind: "project", project });
  });
});

describe("createProjectLayers — density mode", () => {
  it("returns a CPU-aggregated HexagonLayer so picks carry their points", () => {
    const layers = createProjectLayers(projects, "density");
    expect(layers).toHaveLength(1);
    const layer = layers[0];
    if (!(layer instanceof HexagonLayer)) throw new Error("expected hexagon layer");
    expect(layer.props.data).toBe(projects);
    expect(layer.props.gpuAggregation).toBe(false);
  });

  it("emits the clicked hexagon as a cluster selection", () => {
    const onSelect = vi.fn<(s: ProjectSelection) => void>();
    const layer = createProjectLayers(projects, "density", { onSelect })[0];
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
