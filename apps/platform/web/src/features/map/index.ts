import { lazy } from "react";

// The screen is lazy so that importing this feature (for its prefetch) never pulls maplibre and
// deck.gl into the first page load: they arrive with the screen's own chunk (HIF-247).
export const MapScreen = lazy(() => import("./MapScreen").then((m) => ({ default: m.MapScreen })));
export { findProjectCase, prefetchMap } from "./data";
export type { OpenProject } from "./ProjectPanel";
