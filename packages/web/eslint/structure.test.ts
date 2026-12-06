// Every structure rule of ADR-0021 fails on a fixture that breaks it, with a message that names
// the rule, and stays quiet on the fixtures that follow it.
import path from "node:path";

import { ESLint } from "eslint";
import tseslint from "typescript-eslint";
import { describe, expect, it } from "vitest";

import { structureConfig, uiOnlyConfig } from "./index.js";

const FIXTURES = path.join(import.meta.dirname, "fixtures");
const APP = path.join(FIXTURES, "app");

const appLint = new ESLint({
  cwd: APP,
  overrideConfigFile: true,
  overrideConfig: structureConfig({
    src: path.join(APP, "src"),
    project: path.join(APP, "tsconfig.json"),
    legacy: ["old"],
  }),
});

const uiLint = new ESLint({
  cwd: FIXTURES,
  overrideConfigFile: true,
  overrideConfig: [
    { files: ["**/*.{ts,tsx}"], languageOptions: { parser: tseslint.parser } },
    ...uiOnlyConfig(["ui/**"]),
  ],
});

async function problems(linter: ESLint, file: string) {
  const [result] = await linter.lintFiles([file]);
  return (result?.messages ?? []).map((m) => ({ rule: m.ruleId, message: m.message }));
}

describe("hif/structure", () => {
  it.each([
    ["src/main.tsx"],
    ["src/app/App.tsx"],
    ["src/features/projects/index.ts"],
    ["src/features/projects/ProjectList.tsx"],
    ["src/features/projects/data/queries.ts"],
    ["src/features/map/Map.tsx"],
    ["src/api/client.ts"],
    ["src/lib/clamp.ts"],
    ["src/app/ExplicitIndex.tsx"],
    ["src/features/projects/types.ts"],
    ["src/api/errors.ts"],
    ["src/old/Thing.tsx"],
    ["src/features/map/UsesOld.tsx"],
  ])("accepts %s", async (file) => {
    expect(await problems(appLint, path.join(APP, file))).toEqual([]);
  });

  it.each([
    ["src/features/map/UsesProjects.tsx", "features do not import each other"],
    ["src/app/PastEntry.tsx", "through its index.ts"],
    ["src/app/CallsApi.tsx", "Only a feature's data code"],
    ["src/features/projects/ValueFromApi.tsx", "Only a feature's data code"],
    ["src/features/map/UsesApp.tsx", "features/ must not import app/"],
    ["src/lib/UsesFeature.ts", "lib/ must not import features/"],
    ["src/lib/UsesApi.ts", "lib/ must not import api/"],
    ["src/widgets/Widget.tsx", "src/widgets is not a level"],
  ])("refuses %s", async (file, expected) => {
    const found = await problems(appLint, path.join(APP, file));
    expect(found.map((p) => p.rule)).toEqual(["hif/structure"]);
    expect(found[0]?.message).toContain(expected);
    expect(found[0]?.message).toContain("ADR-0021");
  });

  it("refuses an import cycle", async () => {
    const found = await problems(appLint, path.join(APP, "src/features/cycle/a.ts"));
    expect(found.map((p) => p.rule)).toEqual(["import-x/no-cycle"]);
  });
});

describe("the legacy option", () => {
  it.each([["features"], ["app"], ["api"], ["lib"], ["main"]])(
    "refuses to declare the level %s legacy",
    async (level) => {
      const lint = new ESLint({
        cwd: APP,
        overrideConfigFile: true,
        overrideConfig: structureConfig({
          src: path.join(APP, "src"),
          project: path.join(APP, "tsconfig.json"),
          legacy: [level],
        }),
      });
      await expect(lint.lintFiles([path.join(APP, "src/app/App.tsx")])).rejects.toThrow(
        /cannot be legacy/
      );
    }
  );
});

describe("ui/ stays domain-free", () => {
  it("accepts react and its own files", async () => {
    expect(await problems(uiLint, path.join(FIXTURES, "ui/Fine.tsx"))).toEqual([]);
  });

  it.each([["ui/UsesApp.tsx"], ["ui/UsesQuery.tsx"]])("refuses %s", async (file) => {
    const found = await problems(uiLint, path.join(FIXTURES, file));
    expect(found.map((p) => p.rule)).toEqual(["no-restricted-imports"]);
    expect(found[0]?.message).toContain("domain-free");
  });
});
