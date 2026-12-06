// `packages/map-data`'s two files are static JSON, not the backend's OpenAPI'd API, but
// "HTTP from the frontend only in src/api/" (AGENTS.md rule 7) still applies: this is the one
// place that fetches them. `vite.config.ts`'s `map-data` plugin serves them at `/map-data/*`
// in dev and emits them at the same path in a build.
export async function fetchMapData(path: string): Promise<unknown> {
  const response = await fetch(path);
  if (!response.ok) {
    throw new Error(`HTTP ${String(response.status)} loading ${path}`);
  }
  return (await response.json()) as unknown;
}
