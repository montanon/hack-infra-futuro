import { HexagonLayer } from "@deck.gl/aggregation-layers";
import { ScatterplotLayer } from "@deck.gl/layers";

import type { Project, ProjectStatus } from "@/map/seed";

/** Which deck.gl view of the projects is on the map. */
export type LayerMode = "points" | "density";

/** What the map emits when the user picks a feature. The card renders this. */
export type ProjectSelection =
  | { kind: "none" }
  | { kind: "project"; project: Project }
  | { kind: "cluster"; count: number; projects: Project[] };

// Three outcomes a reader cares about — it went through, it was refused, it is still being
// decided — plus grey for the several ways a file ends without a decision on its merits.
const GREEN: [number, number, number] = [63, 185, 80];
const AMBER: [number, number, number] = [230, 180, 60];
const RED: [number, number, number] = [244, 96, 84];
const GREY: [number, number, number] = [140, 150, 160];

export const STATUS_COLORS: Record<ProjectStatus, [number, number, number]> = {
  Aprobado: GREEN,
  "En Calificación": AMBER,
  "En Admisión": AMBER,
  Rechazado: RED,
  Revocado: RED,
  "No Admitido a Tramitación": RED,
  Desistido: GREY,
  "No calificado": GREY,
  Caducado: GREY,
  Abandonado: GREY,
  "Renuncia RCA": GREY,
};

/** Light-to-dark ramp for the density view. */
export const HEXAGON_COLOR_RANGE: [number, number, number][] = [
  [230, 243, 255],
  [158, 202, 225],
  [107, 174, 214],
  [66, 146, 198],
  [33, 113, 181],
  [8, 81, 156],
];

export interface ProjectLayerHandlers {
  onSelect?: (selection: ProjectSelection) => void;
}

function isProject(value: unknown): value is Project {
  if (typeof value !== "object" || value === null) return false;
  const v = value as Record<string, unknown>;
  return (
    typeof v.id === "number" &&
    typeof v.name === "string" &&
    typeof v.comuna === "string" &&
    Array.isArray(v.position) &&
    typeof v.status === "string" &&
    typeof v.sector === "string" &&
    typeof v.year === "number"
  );
}

interface HexBin {
  count: number;
  points: Project[];
}

/** HexagonLayer pick objects carry `count` and (with CPU aggregation) `points`. */
function readHexBin(value: unknown): HexBin | undefined {
  if (typeof value !== "object" || value === null) return undefined;
  const v = value as Record<string, unknown>;
  if (typeof v.count !== "number") return undefined;
  const points = Array.isArray(v.points) ? v.points.filter(isProject) : [];
  return { count: v.count, points };
}

/**
 * Pure layer factory: builds the deck.gl layer list for a project set. Kept free of
 * React and map instances so it is unit-testable without a GL context.
 */
export function createProjectLayers(
  projects: Project[],
  mode: LayerMode,
  handlers: ProjectLayerHandlers = {}
): (ScatterplotLayer<Project> | HexagonLayer<Project>)[] {
  const { onSelect } = handlers;
  if (mode === "density") {
    return [
      new HexagonLayer<Project>({
        id: "projects-density",
        data: projects,
        pickable: true,
        autoHighlight: true,
        // CPU aggregation keeps `points` in the pick info (GPU bins report counts only)
        // and works the same on any device at this data size.
        gpuAggregation: false,
        radius: 15000,
        coverage: 0.9,
        extruded: false,
        getPosition: (p) => p.position,
        colorRange: HEXAGON_COLOR_RANGE,
        onClick: (info) => {
          const bin = readHexBin(info.object);
          if (bin) onSelect?.({ kind: "cluster", count: bin.count, projects: bin.points });
          return true;
        },
      }),
    ];
  }
  return [
    new ScatterplotLayer<Project>({
      id: "projects-points",
      data: projects,
      pickable: true,
      autoHighlight: true,
      radiusUnits: "meters",
      getRadius: 8000,
      radiusMinPixels: 2.5,
      radiusMaxPixels: 12,
      stroked: true,
      lineWidthMinPixels: 1,
      opacity: 0.85,
      getPosition: (p) => p.position,
      getFillColor: (p) => STATUS_COLORS[p.status],
      getLineColor: [15, 23, 32, 180],
      onClick: (info) => {
        const object: unknown = info.object;
        if (isProject(object)) onSelect?.({ kind: "project", project: object });
        return true;
      },
    }),
  ];
}
