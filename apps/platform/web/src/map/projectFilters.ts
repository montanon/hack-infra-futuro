import { OUTCOMES } from "@/map/outcomes";
import type { Outcome } from "@/map/outcomes";
import type { Project } from "@/map/dataset";

/**
 * What the reader has narrowed the map down to. Pure, so the count on screen and the symbols
 * on the map are always derived from the same filter.
 */
export interface ProjectFilter {
  /** Outcomes to draw. Empty means the reader unchecked everything: nothing is drawn. */
  outcomes: ReadonlySet<Outcome>;
  /** e-SEIA typology, verbatim as the dataset reports it; null means every sector. */
  sector: string | null;
  /** Filing years to keep, both ends included, in either order. */
  years: [number, number];
  /**
   * A large share of the projects carry no filing year — SNIFA has no matching row (the exact
   * count is in `packages/map-data/manifest.json`, and the UI reads it from the loaded data).
   * The year range cannot silently drop them, so whether they count as "within range" is its
   * own, visible choice (a checkbox in `ProjectFilters`), not an assumption baked into the
   * slider. Defaults to included: a year filter should narrow what has a year, not also hide
   * everything that does not.
   */
  includeUnknownYear: boolean;
}

export const ALL_OUTCOMES_FILTER: ReadonlySet<Outcome> = new Set(OUTCOMES);

export function filterProjects(
  projects: readonly Project[],
  filter: ProjectFilter
): readonly Project[] {
  const { outcomes, sector, includeUnknownYear } = filter;
  const [a, b] = filter.years;
  const from = Math.min(a, b);
  const to = Math.max(a, b);
  if (outcomes.size === 0) return [];
  const all = outcomes.size === OUTCOMES.length;
  return projects.filter((project) => {
    const yearOk =
      project.year === null ? includeUnknownYear : project.year >= from && project.year <= to;
    return (
      yearOk &&
      (sector === null || project.sector === sector) &&
      (all || outcomes.has(project.status))
    );
  });
}

export interface SectorCount {
  sector: string;
  count: number;
}

/**
 * The sectors present, busiest first. The real dataset carries e-SEIA's typology table, and
 * many projects carry no sector at all — so the filter offers what the data
 * actually holds rather than a tidier taxonomy we would have invented (AGENTS.md rule 10).
 * Projects with no sector are not listed here; they stay visible under "Todas" (`sector: null`).
 * Ties break alphabetically so the list does not reshuffle between loads.
 */
export function sectorsByFrequency(projects: readonly Project[]): SectorCount[] {
  const counts = new Map<string, number>();
  for (const project of projects) {
    if (project.sector === null) continue;
    counts.set(project.sector, (counts.get(project.sector) ?? 0) + 1);
  }
  return [...counts]
    .map(([sector, count]) => ({ sector, count }))
    .sort((x, y) => y.count - x.count || x.sector.localeCompare(y.sector));
}
