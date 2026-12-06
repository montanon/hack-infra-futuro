import { fetchMapData } from "@/api/mapData";
import type { Outcome } from "@/map/outcomes";

/**
 * Loads the map's project set from `packages/map-data` (served at `/map-data/*`, see
 * `vite.config.ts`): `scripts/build_map_dataset.py` writes `projects.json` and
 * `manifest.json` from the SEA's own validated-location export and SMA's enrichment.
 *
 * The payload is columnar (`scripts/map_dataset/pack.py`'s docstring is the authoritative
 * description): `comuna`/`sector` are indexes into string tables, or `null` when SNIFA has no
 * row for that project; `instrument`, `status` and `year` are `null` when unknown. `columns`
 * is validated against what this module expects so a shape change fails loudly into the
 * caller's empty state, instead of being silently mis-read column by column.
 */

export type Instrument = "DIA" | "EIA";

export interface Project {
  id: number;
  name: string;
  /** [longitude, latitude] — deck.gl positions are lon/lat. */
  position: [number, number];
  /** `null` when the source publishes no icon for the project — never guessed. */
  instrument: Instrument | null;
  status: Outcome;
  comuna: string | null;
  sector: string | null;
  year: number | null;
  /**
   * `true` for kernel-only rows (HIF-167): the project is real, but its declared coordinates
   * never passed the SEA's validation. Drawn muted, never with a validated project's visual
   * weight, and disclosed in the UI as "ubicación declarada no validada por el SEA".
   */
  locationUnvalidated: boolean;
}

const COLUMNS = [
  "id",
  "name",
  "lon",
  "lat",
  "instrument",
  "status",
  "comuna",
  "sector",
  "year",
  "location_suspect",
  "location_unvalidated",
] as const;

interface RawPayload {
  columns: string[];
  comunas: string[];
  sectors: string[];
  rows: unknown[][];
}

interface ManifestSource {
  publisher: string;
  licence: string;
  attribution: string;
}

interface ManifestCounts {
  location_suspect: number;
  location_unvalidated: number;
}

export interface DatasetManifest {
  capture_date: string;
  scope: string;
  sources: ManifestSource[];
  counts: ManifestCounts;
}

export interface ProjectDataset {
  projects: Project[];
  /** What the data is, so a reader does not take it for every SEIA project. */
  scope: string;
  /** The publisher attributions from the manifest, joined for display. */
  attribution: string;
  /** When the source was captured — surfaced because the manifest carries it. */
  captured: string;
  /**
   * Rows the pipeline flagged `location_suspect` (HIF-70): excluded from `projects` so the map
   * never draws them, counted here so the UI can disclose what is hidden.
   */
  locationSuspectCount: number;
  /**
   * Rows drawn muted because the SEA never validated their declared location (HIF-167):
   * counted here so the UI discloses them with honest wording.
   */
  locationUnvalidatedCount: number;
}

function isPayload(value: unknown): value is RawPayload {
  if (typeof value !== "object" || value === null) return false;
  const p = value as Record<string, unknown>;
  const columns: unknown = p.columns;
  return (
    Array.isArray(columns) &&
    columns.length === COLUMNS.length &&
    COLUMNS.every((name, i) => columns[i] === name) &&
    Array.isArray(p.rows) &&
    Array.isArray(p.comunas) &&
    Array.isArray(p.sectors)
  );
}

function isManifest(value: unknown): value is DatasetManifest {
  if (typeof value !== "object" || value === null) return false;
  const m = value as Record<string, unknown>;
  const counts: unknown = m.counts;
  return (
    typeof m.capture_date === "string" &&
    typeof m.scope === "string" &&
    Array.isArray(m.sources) &&
    m.sources.every(
      (source: unknown) =>
        typeof source === "object" &&
        source !== null &&
        typeof (source as Record<string, unknown>).attribution === "string"
    ) &&
    typeof counts === "object" &&
    counts !== null &&
    typeof (counts as Record<string, unknown>).location_suspect === "number" &&
    typeof (counts as Record<string, unknown>).location_unvalidated === "number"
  );
}

const ID = 0;
const NAME = 1;
const LON = 2;
const LAT = 3;
const INSTRUMENT = 4;
const STATUS = 5;
const COMUNA = 6;
const SECTOR = 7;
const YEAR = 8;
const LOCATION_SUSPECT = 9;
const LOCATION_UNVALIDATED = 10;

const KNOWN_OUTCOMES = new Set<string>(["aprobado", "en_calificacion", "no_aprobado"]);

function toOutcome(value: unknown): Outcome {
  return typeof value === "string" && KNOWN_OUTCOMES.has(value) ? (value as Outcome) : "unknown";
}

function lookup(table: string[], at: unknown): string | null {
  return typeof at === "number" ? (table[at] ?? null) : null;
}

/** Pure: one positional row becomes one map project, or null when it cannot be placed. */
export function toProject(row: unknown[], payload: RawPayload): Project | null {
  // The pipeline keeps territorially suspect rows in the dataset (flagged, never corrected);
  // the map does not draw them — the manifest's count is what the UI discloses instead.
  if (row[LOCATION_SUSPECT] === true) return null;
  const id = row[ID];
  const lon = row[LON];
  const lat = row[LAT];
  const rawInstrument = row[INSTRUMENT];
  const instrument: Instrument | null =
    rawInstrument === "DIA" || rawInstrument === "EIA" ? rawInstrument : null;
  const name = row[NAME];
  // Only an unplaceable row is dropped; an unknown instrument or status is data, not a defect
  // (the capture publishes some projects with no icon — dropping them would make the map
  // disagree with the manifest's count).
  if (typeof id !== "number" || typeof lon !== "number" || typeof lat !== "number") return null;
  const year = row[YEAR];
  return {
    id,
    // Every project in the dataset has a name from the KMZ; a fallback only guards a row this
    // module cannot yet explain, so the card never shows an empty heading.
    name: typeof name === "string" && name.length > 0 ? name : `Proyecto ${String(id)}`,
    position: [lon, lat],
    instrument,
    status: toOutcome(row[STATUS]),
    comuna: lookup(payload.comunas, row[COMUNA]),
    sector: lookup(payload.sectors, row[SECTOR]),
    year: typeof year === "number" ? year : null,
    locationUnvalidated: row[LOCATION_UNVALIDATED] === true,
  };
}

/** Pure: the payload becomes projects, skipping rows this module cannot place. */
export function toProjects(payload: unknown): Project[] {
  if (!isPayload(payload)) return [];
  const projects: Project[] = [];
  for (const row of payload.rows) {
    const project = Array.isArray(row) ? toProject(row, payload) : null;
    if (project) projects.push(project);
  }
  return projects;
}

/**
 * Loads and validates the dataset. Unlike the old capture-or-simulate loader, this throws on
 * trouble: there is no invented fallback to fall back to (AGENTS.md rule 10), so a failed
 * fetch or a shape change must surface as the caller's named error state, never as an empty map.
 */
export async function loadProjectDataset(
  fetchJsonImpl: (path: string) => Promise<unknown> = fetchMapData
): Promise<ProjectDataset> {
  const [rawPayload, rawManifest] = await Promise.all([
    fetchJsonImpl("/map-data/projects.json"),
    fetchJsonImpl("/map-data/manifest.json"),
  ]);

  const projects = toProjects(rawPayload);
  if (projects.length === 0) {
    throw new Error("The dataset held no usable project — its shape may have changed");
  }
  if (!isManifest(rawManifest)) {
    throw new Error("The dataset's manifest is missing or has an unexpected shape");
  }

  return {
    projects,
    scope: rawManifest.scope,
    attribution: rawManifest.sources.map((source) => source.attribution).join(" · "),
    captured: rawManifest.capture_date,
    locationSuspectCount: rawManifest.counts.location_suspect,
    locationUnvalidatedCount: rawManifest.counts.location_unvalidated,
  };
}

/** The span of filing years, ignoring the projects with no known year. */
export function yearRange(projects: readonly Project[]): [number, number] {
  const years = projects
    .map((project) => project.year)
    .filter((year): year is number => year !== null);
  if (years.length === 0) {
    const now = new Date().getFullYear();
    return [now, now];
  }
  return years.reduce<[number, number]>(
    ([lo, hi], year) => [Math.min(lo, year), Math.max(hi, year)],
    [Number.POSITIVE_INFINITY, Number.NEGATIVE_INFINITY]
  );
}
