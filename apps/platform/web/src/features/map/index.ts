import type { QueryClient } from "@hif/web/query";
import { lazy } from "react";

import { prefetchMap } from "./data";

// The screen is lazy so that importing this feature (for its prefetch) never pulls maplibre and
// deck.gl into the first page load: they arrive with the screen's own chunk (HIF-247).
const loadScreen = () => import("./MapScreen");
export const MapScreen = lazy(() => loadScreen().then((m) => ({ default: m.MapScreen })));

/**
 * Everything the map screen waits on, started before it opens (HIF-247): its chunk (maplibre and
 * deck.gl), the basemap style and the projects. Never rejects; the screen reports its own failures.
 */
export function warmMap(client: QueryClient): Promise<void> {
  void loadScreen().catch(() => undefined);
  return prefetchMap(client);
}

export { findProjectCase } from "./data";
export type { OpenProject } from "./ProjectPanel";
