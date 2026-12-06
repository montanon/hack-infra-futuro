import { uiOnlyConfig, webConfig } from "./eslint/index.js";

export default [
  ...webConfig({ root: import.meta.dirname, structure: false, ignores: ["eslint/fixtures"] }),
  ...uiOnlyConfig(["src/ui/**"]),
];
