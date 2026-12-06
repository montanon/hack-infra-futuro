// The Vite and Vitest config both apps share (ADR-0021):
//
//   import { webAppConfig } from "@hif/web/vite";
//   export default webAppConfig({ root: import.meta.dirname, port: 5174, apiPort: 8001 });
import path from "node:path";

import react from "@vitejs/plugin-react";
import { defineConfig } from "vitest/config";

/**
 * @param {{ root: string, port: number, apiPort: number, plugins?: import("vite").PluginOption[] }} options
 */
export function webAppConfig({ root, port, apiPort, plugins = [] }) {
  return defineConfig({
    plugins: [react(), ...plugins],
    resolve: { alias: { "@": path.join(root, "src") } },
    server: { port, strictPort: true, proxy: { "/api": `http://localhost:${String(apiPort)}` } },
    test: {
      environment: "jsdom",
      setupFiles: ["@hif/web/test-setup"],
      restoreMocks: true,
      css: true,
    },
  });
}
