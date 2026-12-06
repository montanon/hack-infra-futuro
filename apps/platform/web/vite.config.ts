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
        const pathname = req.url ? new URL(req.url, "http://localhost").pathname : "";
        if (!pathname.startsWith("/map-data/")) {
          next();
          return;
        }
        const name = pathname.slice("/map-data/".length);
        if (!MAP_DATA_FILES.includes(name)) {
          next();
          return;
        }
        const file = path.join(MAP_DATA_DIR, name);
        // An absent dataset means the pipeline skipped (ADR-0014) or `make map-data` was never
        // run: answer 404, because an unhandled stream error would take the dev server down.
        if (!existsSync(file)) {
          res.statusCode = 404;
          res.end(`${name} is not built yet — run \`make map-data\` with SEIA_DATA_DIR set`);
          return;
        }
        res.setHeader("Content-Type", "application/json");
        const stream = createReadStream(file);
        stream.on("error", next);
        stream.pipe(res);
      });
    },
    async generateBundle() {
      for (const name of MAP_DATA_FILES) {
        const file = path.join(MAP_DATA_DIR, name);
        // Never ship a build without the dataset: the map would load as a permanent error
        // panel while CI stays green. Fail here instead.
        if (!existsSync(file)) {
          this.error(`map-data: ${file} is missing — run \`make map-data\` with SEIA_DATA_DIR set`);
        }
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
