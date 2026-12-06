import type { Outcome } from "@/map/outcomes";

/** One project as the map draws it; `features/map/data.ts` builds these from the projects API. */

export type Instrument = "DIA" | "EIA";

export interface Project {
  id: number;
  name: string;
  /** [longitude, latitude] — deck.gl positions are lon/lat. */
  position: [number, number];
  /** `null` when e-SEIA gives no instrument — never guessed. */
  instrument: Instrument | null;
  status: Outcome;
  comuna: string | null;
  sector: string | null;
  year: number | null;
  /**
   * The e-SEIA id of the expediente the point is drawn at: what the ficha opens (HIF-51).
   * `null` for an expediente from another origin, which has no e-SEIA ficha.
   */
  seiaId: number | null;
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
