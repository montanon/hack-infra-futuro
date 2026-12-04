import { describe, expect, it } from "vitest";
import { getWorkerUrl } from "maplibre-gl";

import { ensureMaplibreWorker } from "./worker";

describe("ensureMaplibreWorker", () => {
  it("pins the packaged worker file so Vite dev can serve it", () => {
    // Without the pin, getWorkerUrl() is "" under test/build tooling and the map
    // fails to load in `npm run dev` (the derived URL 404s under .vite/deps).
    ensureMaplibreWorker();
    expect(getWorkerUrl()).toContain("maplibre-gl-worker");
  });
});
