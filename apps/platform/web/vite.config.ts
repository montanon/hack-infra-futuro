import { webAppConfig } from "@hif/web/vite";
import { mergeConfig } from "vite";

// Heavy vendor libraries get their own chunks: they change rarely, so the browser keeps them
// cached across releases, and the map's libraries stay out of every other screen's download.
// Vite's preload helper (used by the entry) is pinned to the react chunk: left alone it lands in
// a vendor chunk and drags that chunk (deck.gl) into the first page load.
const codeSplitting = {
  groups: [
    {
      name: "react",
      test: /preload-helper|node_modules[\\/](react|react-dom|scheduler)[\\/]/,
      priority: 40,
    },
    { name: "tanstack", test: /node_modules[\\/]@tanstack[\\/]/, priority: 30 },
    { name: "maplibre", test: /node_modules[\\/]maplibre-gl[\\/]/, priority: 20 },
    {
      name: "deckgl",
      test: /node_modules[\\/]@(deck|luma|math|loaders|probe)\.gl[\\/]/,
      priority: 10,
    },
  ],
};

export default mergeConfig(
  webAppConfig({
    root: import.meta.dirname,
    port: 5173,
    apiPort: 8000,
  }),
  {
    build: { rolldownOptions: { output: { codeSplitting } } },
  }
);
