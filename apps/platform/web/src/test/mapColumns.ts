/**
 * Builds `GET /api/map/projects`' columnar answer (HIF-247) from one object per project, so tests
 * can state their projects plainly and still hand the client exactly what the API sends.
 */
import type { MapProjects } from "@/api/client";

export interface MapRow {
  id: number;
  seia_id: number | null;
  name: string;
  lon: number;
  lat: number;
  instrument: string | null;
  listing_status: string | null;
  typology_name: string | null;
  comunas_text: string | null;
  filed_year: number | null;
}

function coded(values: readonly (string | null)[]): MapProjects["instrument"] {
  const distinct: string[] = [];
  const codes = values.map((value) => {
    if (value === null) return null;
    const at = distinct.indexOf(value);
    if (at >= 0) return at;
    distinct.push(value);
    return distinct.length - 1;
  });
  return { values: distinct, codes };
}

export function mapColumns(
  rows: readonly MapRow[],
  notes: { truncated?: boolean; offshore?: number } = {}
): MapProjects {
  return {
    count: rows.length,
    id: rows.map((r) => r.id),
    seia_id: rows.map((r) => r.seia_id),
    name: rows.map((r) => r.name),
    lon: rows.map((r) => r.lon),
    lat: rows.map((r) => r.lat),
    filed_year: rows.map((r) => r.filed_year),
    instrument: coded(rows.map((r) => r.instrument)),
    listing_status: coded(rows.map((r) => r.listing_status)),
    typology_name: coded(rows.map((r) => r.typology_name)),
    comunas_text: coded(rows.map((r) => r.comunas_text)),
    truncated: notes.truncated ?? false,
    offshore: notes.offshore ?? 0,
  };
}

/** No projects at all: what an empty box answers. */
export const NO_MAP_PROJECTS: MapProjects = mapColumns([]);
