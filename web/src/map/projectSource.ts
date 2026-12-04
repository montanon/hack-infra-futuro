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

/** One record as the capture writes it. Deliberately no proponent: see the script. */
export interface SeiaRecord {
  id: string;
  name: string;
  region: string;
  comuna: string;
  instrument: string;
  /** dd/mm/yyyy, as e-SEIA formats it. */
  filed: string;
  status: string;
  typology: string;
  investmentMMUSD: number | null;
  position: [number, number];
  url: string;
}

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

/** `dd/mm/yyyy` → year. Returns NaN for anything else, which the caller filters out. */
export function filedYear(filed: string): number {
  const match = /^\d{2}\/\d{2}\/(\d{4})$/.exec(filed);
  return match ? Number(match[1]) : Number.NaN;
}

function isUsable(record: unknown): record is SeiaRecord {
  if (typeof record !== "object" || record === null) return false;
  const r = record as Record<string, unknown>;
  const position: unknown = r.position;
  return (
    typeof r.id === "string" &&
    typeof r.name === "string" &&
    Array.isArray(position) &&
    position.length === 2 &&
    Number.isFinite(position[0]) &&
    Number.isFinite(position[1]) &&
    Number.isFinite(filedYear(String(r.filed)))
  );
}

/** Pure: one captured record becomes one map project. */
export function toProject(record: SeiaRecord): Project {
  return {
    id: Number(record.id),
    name: record.name,
    comuna: record.comuna,
    position: [record.position[0], record.position[1]],
    status: normaliseStatus(record.status),
    sector: record.typology,
    presentation: (record.instrument === "EIA" ? "EIA" : "DIA") satisfies ProjectPresentation,
    year: filedYear(record.filed),
  } as Project;
}

/** Pure: the whole payload becomes projects, skipping records the map cannot place. */
export function toProjects(payload: unknown): Project[] {
  return Array.isArray(payload) ? payload.filter(isUsable).map(toProject) : [];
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
