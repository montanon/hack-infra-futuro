import type { Project, ProjectPresentation, ProjectStatus } from "@/map/seed";
import { fetchSeiaDataset, type RawDataset } from "@/api/seiaDataset";
import { generateProjects } from "@/map/seed";

/**
 * Where the map's projects come from: the real SEIA capture if it is there, the seed if not.
 *
 * `scripts/fetch_seia_projects.py` writes `public/data/seia-projects.json` from the SEA's own
 * search endpoints. The file is static, so the demo keeps working with no network; if it is
 * missing or malformed the map falls back to the generated projects rather than showing an
 * empty country, and says which it is showing — a figure from invented data must never be
 * presented as a fact (AGENTS.md rule 10).
 */

export type ProjectOrigin = "seia" | "simulated";

export interface ProjectDataset {
  projects: Project[];
  origin: ProjectOrigin;
  /** What to show the viewer about where these came from. */
  attribution: string;
  captured: string | undefined;
}

/**
 * The capture's columnar payload. Objects would repeat the keys, the 16 region names, the
 * ~346 commune names and the ~200 typologies 28,605 times over — 14 MB instead of 3.9. Each
 * repeated string is written once into a table; a project is a positional row that indexes
 * into them. `columns` names the positions so a shape change is caught instead of silently
 * mis-read.
 */
export interface SeiaPayload {
  columns: string[];
  regions: string[];
  comunas: string[];
  statuses: string[];
  typologies: string[];
  projects: unknown[][];
}

/** Position of each field in a row, in the order the capture writes them. */
export const COLUMNS = [
  "id",
  "name",
  "region",
  "comuna",
  "status",
  "typology",
  "isEIA",
  "year",
  "lon",
  "lat",
  "investmentMMUSD",
] as const;

const ID = 0;
const NAME = 1;
const COMUNA = 3;
const STATUS = 4;
const TYPOLOGY = 5;
const IS_EIA = 6;
const YEAR = 7;
const LON = 8;
const LAT = 9;

/** The statuses e-SEIA actually returns (`projectStatus[]`, corpus seia/systems-and-data.md). */
const KNOWN_STATUSES = new Set<string>([
  "Aprobado",
  "Rechazado",
  "En Calificación",
  "Desistido",
  "No Admitido a Tramitación",
  "No calificado",
  "Caducado",
  "Abandonado",
  "Revocado",
  "Renuncia RCA",
  "En Admisión",
]);

export function normaliseStatus(value: string): ProjectStatus {
  return (KNOWN_STATUSES.has(value) ? value : "No calificado") as ProjectStatus;
}

function isPayload(value: unknown): value is SeiaPayload {
  if (typeof value !== "object" || value === null) return false;
  const p = value as Record<string, unknown>;
  const columns: unknown = p.columns;
  // A shape change must fail loudly into the fallback, not be mis-read column by column.
  return (
    Array.isArray(columns) &&
    columns.length === COLUMNS.length &&
    COLUMNS.every((name, i) => columns[i] === name) &&
    Array.isArray(p.projects) &&
    ["regions", "comunas", "statuses", "typologies"].every((table) => Array.isArray(p[table]))
  );
}

function lookup(table: string[], at: unknown): string {
  if (typeof at !== "number") return "";
  return table[at] ?? "";
}

/** Pure: one positional row becomes one map project, or null when it cannot be placed. */
export function toProject(row: unknown[], payload: SeiaPayload): Project | null {
  const lon = row[LON];
  const lat = row[LAT];
  const year = row[YEAR];
  if (typeof lon !== "number" || typeof lat !== "number" || typeof year !== "number") return null;
  return {
    id: Number(row[ID]),
    name: typeof row[NAME] === "string" ? row[NAME] : "",
    comuna: lookup(payload.comunas, row[COMUNA]),
    position: [lon, lat],
    status: normaliseStatus(lookup(payload.statuses, row[STATUS])),
    sector: lookup(payload.typologies, row[TYPOLOGY]),
    presentation: (row[IS_EIA] === 1 ? "EIA" : "DIA") satisfies ProjectPresentation,
    year,
  } as Project;
}

/** Pure: the payload becomes projects, skipping rows the map cannot place. */
export function toProjects(payload: unknown): Project[] {
  if (!isPayload(payload)) return [];
  const projects: Project[] = [];
  for (const row of payload.projects) {
    const project = Array.isArray(row) ? toProject(row, payload) : null;
    if (project) projects.push(project);
  }
  return projects;
}

export const SIMULATED_ATTRIBUTION =
  "Simulated data — the real SEIA capture is missing, these projects are generated";

export function seaAttribution(captured?: string): string {
  return `Real SEIA projects, Servicio de Evaluación Ambiental${captured ? ` · captured ${captured}` : ""}`;
}

/**
 * Loads the capture, falling back to the seed. Never throws: a missing dataset degrades the
 * demo, it does not break it.
 */
export async function loadProjects(
  fetchDataset: () => Promise<RawDataset> = fetchSeiaDataset
): Promise<ProjectDataset> {
  try {
    const { payload, captured } = await fetchDataset();
    const projects = toProjects(payload);
    if (projects.length === 0) throw new Error("dataset held no usable project");
    return { projects, origin: "seia", attribution: seaAttribution(captured), captured };
  } catch {
    return {
      projects: generateProjects(),
      origin: "simulated",
      attribution: SIMULATED_ATTRIBUTION,
      captured: undefined,
    };
  }
}

/** The span of filing years, and a sane pair when there is nothing to span yet. */
export function yearRange(projects: readonly Project[]): [number, number] {
  if (projects.length === 0) {
    const now = new Date().getFullYear();
    return [now, now];
  }
  return projects.reduce<[number, number]>(
    ([lo, hi], p) => [Math.min(lo, p.year), Math.max(hi, p.year)],
    [Number.POSITIVE_INFINITY, Number.NEGATIVE_INFINITY]
  );
}
