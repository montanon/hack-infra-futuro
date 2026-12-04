/**
 * Reads the captured SEIA dataset. The only place the app fetches it (AGENTS.md rule 7: HTTP
 * from the frontend lives in `src/api/`).
 *
 * This is a static file written by `scripts/fetch_seia_projects.py`, not the backend API, so
 * it is not typed from OpenAPI: the payload comes back `unknown` and `map/projectSource.ts`
 * validates it. Throwing is the contract — the caller decides what to show instead.
 */

export const DATASET_URL = "/data/seia-projects.json";
export const MANIFEST_URL = "/data/seia-projects.manifest.json";

export interface RawDataset {
  payload: unknown;
  /** The capture date from the manifest, when it can be read. */
  captured: string | undefined;
}

async function getJson(url: string): Promise<unknown> {
  const response = await fetch(url);
  if (!response.ok) throw new Error(`${url}: HTTP ${String(response.status)}`);
  return response.json();
}

export async function fetchSeiaDataset(): Promise<RawDataset> {
  const payload = await getJson(DATASET_URL);
  return { payload, captured: await capturedOn() };
}

/** The capture date is a nicety: a missing manifest must not lose the projects. */
async function capturedOn(): Promise<string | undefined> {
  try {
    const manifest = (await getJson(MANIFEST_URL)) as { captured?: unknown };
    return typeof manifest.captured === "string" ? manifest.captured : undefined;
  } catch {
    return undefined;
  }
}
