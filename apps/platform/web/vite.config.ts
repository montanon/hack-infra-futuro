import { createReadStream, existsSync } from "node:fs";
import { readFile } from "node:fs/promises";
import path from "node:path";
import { fileURLToPath, URL } from "node:url";

import react from "@vitejs/plugin-react";
import type { Plugin } from "vite";
import { defineConfig } from "vitest/config";

// `packages/map-data` is a sibling package, not part of this app: it must not be copied into
// the repository a second time (e.g. via `publicDir`). This plugin serves its two files under
// `/map-data/*` in dev and emits them into the build output, reading them from where they live.
const MAP_DATA_DIR = fileURLToPath(new URL("../../../packages/map-data", import.meta.url));
const MAP_DATA_FILES = ["projects.json", "manifest.json"];

function mapDataPlugin(): Plugin {
  return {
    name: "map-data",
    configureServer(server) {
      server.middlewares.use((req, res, next) => {
        const name = req.url ? req.url.replace(/^\/map-data\//, "") : "";
        const file = path.join(MAP_DATA_DIR, name);
        if (!req.url?.startsWith("/map-data/") || !MAP_DATA_FILES.includes(name)) {
          next();
          return;
        }
        res.setHeader("Content-Type", "application/json");
        createReadStream(file).pipe(res);
      });
    },
    async generateBundle() {
      for (const name of MAP_DATA_FILES) {
        const file = path.join(MAP_DATA_DIR, name);
        if (!existsSync(file)) continue;
        this.emitFile({
          type: "asset",
          fileName: `map-data/${name}`,
          source: await readFile(file, "utf-8"),
        });
      }
    },
  };
}

export default defineConfig({
  plugins: [react(), mapDataPlugin()],
  resolve: { alias: { "@": fileURLToPath(new URL("./src", import.meta.url)) } },
  server: { port: 5173, strictPort: true, proxy: { "/api": "http://localhost:8000" } },
  test: {
    environment: "jsdom",
    setupFiles: ["./src/test-setup.ts"],
    restoreMocks: true,
  },
});
