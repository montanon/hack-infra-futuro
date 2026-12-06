// The ESLint preset both web apps share (ADR-0021). Every rule is an error: warnings are noise
// nobody reads.
//
//   import { webConfig } from "@hif/web/eslint";
//   export default webConfig({ root: import.meta.dirname });
//
// `structure: false` keeps the shared rules but skips the folder levels, for an app that has
// not moved into them yet.
import path from "node:path";

import js from "@eslint/js";
import prettier from "eslint-config-prettier";
import { createTypeScriptImportResolver } from "eslint-import-resolver-typescript";
import importX from "eslint-plugin-import-x";
import reactHooks from "eslint-plugin-react-hooks";
import reactRefresh from "eslint-plugin-react-refresh";
import globals from "globals";
import tseslint from "typescript-eslint";

import { structurePlugin } from "./structure.js";

const UI_ONLY =
  "ui/ is the design system: domain-free, props only. It imports react and its own files, nothing else (ADR-0021).";

/**
 * Keep the design system free of data and app code: react and its own files only.
 * @param {string[]} files globs of the ui/ folder
 * @param {string[]} [ignores] globs it does not apply to; tests by default
 * @returns {import("eslint").Linter.Config[]}
 */
export function uiOnlyConfig(files, ignores = ["**/*.test.{ts,tsx}"]) {
  return [
    {
      files,
      ignores,
      rules: {
        "no-restricted-imports": [
          "error",
          { patterns: [{ regex: "^(?!react($|/)|\\./)", message: UI_ONLY }] },
        ],
      },
    },
  ];
}

const NO_FETCH = "Call the API through src/api/client.ts (typed from OpenAPI, ADR-0004).";

/**
 * The cycle check and the folder levels, without type-aware rules: what the fixture tests run.
 * @param {{ src: string, project?: string, legacy?: string[] }} options
 * @returns {import("eslint").Linter.Config[]}
 */
export function structureConfig({ src, project, legacy = [] }) {
  return [
    {
      files: ["**/*.{ts,tsx}"],
      languageOptions: { parser: tseslint.parser },
      plugins: { "import-x": importX, hif: structurePlugin },
      settings: {
        // no-cycle reads every imported file: it needs the TypeScript parser to do so.
        "import-x/parsers": { "@typescript-eslint/parser": [".ts", ".tsx"] },
        "import-x/resolver-next": [
          createTypeScriptImportResolver(project ? { project } : { alwaysTryTypes: true }),
        ],
      },
      rules: {
        "hif/structure": ["error", { src, legacy }],
        "import-x/no-cycle": ["error", { ignoreExternal: true }],
      },
    },
  ];
}

/**
 * @param {{ root: string, structure?: boolean, legacy?: string[], ignores?: string[] }} options
 * @returns {import("eslint").Linter.Config[]}
 */
export function webConfig({ root, structure = true, legacy = [], ignores = [] }) {
  return tseslint.config(
    { ignores: ["dist", "coverage", "node_modules", "src/api/schema.gen.ts", ...ignores] },
    {
      files: ["**/*.{ts,tsx}"],
      extends: [
        js.configs.recommended,
        ...tseslint.configs.strictTypeChecked,
        ...tseslint.configs.stylisticTypeChecked,
      ],
      languageOptions: {
        globals: globals.browser,
        parserOptions: { projectService: true, tsconfigRootDir: root },
      },
      plugins: { "react-hooks": reactHooks, "react-refresh": reactRefresh },
      rules: {
        ...reactHooks.configs.recommended.rules,
        "react-refresh/only-export-components": ["error", { allowConstantExport: true }],
        eqeqeq: ["error", "always"],
        "no-console": ["error", { allow: ["warn", "error"] }],
        complexity: ["error", 10],
        "max-lines": ["error", { max: 300, skipBlankLines: true, skipComments: true }],
        "@typescript-eslint/consistent-type-imports": "error",
        "@typescript-eslint/switch-exhaustiveness-check": "error",
        "@typescript-eslint/no-floating-promises": "error",
        // Every HTTP call goes through the typed client in src/api/ (ADR-0004).
        "no-restricted-globals": ["error", { name: "fetch", message: NO_FETCH }],
        "no-restricted-syntax": [
          "error",
          {
            selector: "CallExpression[callee.object.name='window'][callee.property.name='fetch']",
            message: NO_FETCH,
          },
        ],
      },
    },
    ...(structure
      ? structureConfig({
          src: path.join(root, "src"),
          project: path.join(root, "tsconfig.json"),
          legacy,
        })
      : []),
    {
      files: ["src/api/**"],
      rules: { "no-restricted-globals": "off", "no-restricted-syntax": "off" },
    },
    {
      files: ["**/*.test.{ts,tsx}"],
      rules: { "max-lines": "off", "@typescript-eslint/no-non-null-assertion": "off" },
    },
    {
      files: ["*.config.{js,ts}", "**/*.js"],
      languageOptions: { globals: globals.node },
    },
    prettier
  );
}
