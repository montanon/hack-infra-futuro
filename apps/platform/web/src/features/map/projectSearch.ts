import type { Project } from "@/map/project";

/** Cap suggestions to keep the dropdown scannable over the map. */
export const MAX_SEARCH_RESULTS = 8;

export interface IndexedProject {
  project: Project;
  nameNorm: string;
  expediente: string;
  haystack: string;
}

/** Case- and accent-insensitive normalization, so "nunoa" finds "Ñuñoa" and "biobio" finds "Biobío". */
export function normalizeSearch(text: string): string {
  return text
    .normalize("NFD")
    .replace(/[\u0300-\u036f]/g, "")
    .toLowerCase();
}

/** Pre-computes normalized searchable text once per dataset load so every keystroke stays fast. */
export function indexProjects(projects: readonly Project[]): IndexedProject[] {
  return projects.map((project) => {
    const nameNorm = normalizeSearch(project.name);
    const expediente = project.seiaId !== null ? String(project.seiaId) : "";
    const comunaNorm = project.comuna !== null ? normalizeSearch(project.comuna) : "";
    return {
      project,
      nameNorm,
      expediente,
      haystack: `${nameNorm} ${expediente} ${comunaNorm}`,
    };
  });
}

function matchesTokens(haystack: string, tokens: readonly string[]): boolean {
  return tokens.every((token) => haystack.includes(token));
}

function isPrefixMatch(entry: IndexedProject, normalized: string): boolean {
  return entry.nameNorm.startsWith(normalized) || entry.expediente.startsWith(normalized);
}

/** Filters pre-indexed projects locally by name, expediente or comuna, capped at `limit`. */
export function searchIndexed(
  index: readonly IndexedProject[],
  query: string,
  limit = MAX_SEARCH_RESULTS
): Project[] {
  const normalized = normalizeSearch(query).trim();
  if (normalized === "") return [];
  const tokens = normalized.split(/\s+/);
  const primary: Project[] = [];
  const secondary: Project[] = [];
  for (const entry of index) {
    if (!matchesTokens(entry.haystack, tokens)) continue;
    if (isPrefixMatch(entry, normalized)) {
      primary.push(entry.project);
      if (primary.length >= limit) return primary;
    } else if (secondary.length < limit) {
      secondary.push(entry.project);
    }
  }
  return [...primary, ...secondary].slice(0, limit);
}
