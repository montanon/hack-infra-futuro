import * as maplibregl from "maplibre-gl";
import workerUrl from "maplibre-gl/dist/maplibre-gl-worker.mjs?url";

/**
 * maplibre-gl v6 resolves its worker next to `import.meta.url`, which under Vite's
 * pre-bundled deps points at `.vite/deps/` where no worker file exists — the map then dies
 * with "Worker failed to load". Pin the packaged worker explicitly: it is a single
 * self-contained bundle, so the `?url` asset works in dev and in the production build.
 */
export function ensureMaplibreWorker(): void {
  maplibregl.setWorkerUrl(workerUrl);
}
