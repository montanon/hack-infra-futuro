// `npm run new:feature <name>` (HIF-84): the files it writes, the names it refuses, and that what
// it writes already follows the folder levels of ADR-0021.
import { execFileSync, spawnSync } from "node:child_process";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";

import { ESLint } from "eslint";
import prettier from "prettier";
import { describe, expect, it } from "vitest";

import { structureConfig } from "../eslint/index.js";
import { featureFiles, screenEntry, writeFeature } from "./feature.js";

const APP = path.join(import.meta.dirname, "..", "eslint", "fixtures", "app");

describe("featureFiles", () => {
  it("names the screen after the feature, one word or several", () => {
    expect(Object.keys(featureFiles("proyectos")).sort()).toEqual([
      "ProyectosScreen.test.tsx",
      "ProyectosScreen.tsx",
      "data.ts",
      "index.ts",
    ]);
    const files = featureFiles("permisos-sectoriales");
    expect(files["index.ts"]).toContain(
      'export { PermisosSectorialesScreen } from "./PermisosSectorialesScreen";'
    );
    expect(files["PermisosSectorialesScreen.tsx"]).toContain("Permisos sectoriales");
  });

  it.each([[""], ["Proyectos"], ["mis proyectos"], ["1proyectos"], ["proyectos-"], ["a/b"]])(
    "refuses the name %j",
    (name) => {
      expect(() => featureFiles(name)).toThrow(/lowercase/);
    }
  );

  it.each([["proyectos"], ["permisos-sectoriales"]])(
    "prints the entry for %s already formatted",
    async (name) => {
      const where = path.join(APP, "src", "app", "screens.tsx");
      const list = `const SCREENS = [\n${await screenEntry(name, where)}\n];\n`;
      const options = await prettier.resolveConfig(where);
      expect(await prettier.format(list, { ...options, parser: "typescript" })).toBe(list);
    }
  );

  it("prints the screen-list entry that loads it on first visit", async () => {
    const entry = await screenEntry("proyectos");
    expect(entry).toContain('id: "proyectos"');
    expect(entry).toContain('import("@/features/proyectos")');
    expect(entry).toContain("m.ProyectosScreen");
  });

  it("writes code that follows the folder levels", async () => {
    const lint = new ESLint({
      cwd: APP,
      overrideConfigFile: true,
      overrideConfig: structureConfig({
        src: path.join(APP, "src"),
        project: path.join(APP, "tsconfig.json"),
      }),
    });
    for (const [file, text] of Object.entries(featureFiles("proyectos"))) {
      const filePath = path.join(APP, "src", "features", "proyectos", file);
      const [result] = await lint.lintText(text, { filePath });
      expect(result?.messages.map((m) => `${file}: ${m.message}`)).toEqual([]);
    }
  });
});

describe("writeFeature", () => {
  it("writes the folder, and refuses to overwrite one that exists", () => {
    const src = fs.mkdtempSync(path.join(os.tmpdir(), "hif-feature-"));
    writeFeature(src, "proyectos");
    expect(fs.readdirSync(path.join(src, "features", "proyectos")).sort()).toEqual([
      "ProyectosScreen.test.tsx",
      "ProyectosScreen.tsx",
      "data.ts",
      "index.ts",
    ]);
    expect(() => {
      writeFeature(src, "proyectos");
    }).toThrow(/already exists/);
  });
});

describe("the command", () => {
  it("runs through the symlink npm puts in node_modules/.bin, and prints the screen entry", () => {
    const dir = fs.mkdtempSync(path.join(os.tmpdir(), "hif-bin-"));
    const link = path.join(dir, "hif-new-feature");
    fs.symlinkSync(path.join(import.meta.dirname, "feature.js"), link);
    fs.mkdirSync(path.join(dir, "src", "app"), { recursive: true });
    fs.writeFileSync(path.join(dir, "src", "app", "screens.tsx"), "");
    const out = execFileSync(process.execPath, [link, "proyectos"], { cwd: dir, encoding: "utf8" });
    expect(out).toContain('id: "proyectos"');
    expect(fs.existsSync(path.join(dir, "src", "features", "proyectos", "index.ts"))).toBe(true);
  });

  it("refuses to run outside an app's folder", () => {
    const dir = fs.mkdtempSync(path.join(os.tmpdir(), "hif-bin-"));
    const script = path.join(import.meta.dirname, "feature.js");
    const run = spawnSync(process.execPath, [script, "proyectos"], { cwd: dir, encoding: "utf8" });
    expect(run.status).toBe(1);
    expect(run.stderr).toMatch(/app's folder/);
    expect(fs.existsSync(path.join(dir, "src"))).toBe(false);
  });

  it("fails with a message on a bad name", () => {
    const dir = fs.mkdtempSync(path.join(os.tmpdir(), "hif-bin-"));
    const run = spawnSync(
      process.execPath,
      [path.join(import.meta.dirname, "feature.js"), "Mala"],
      {
        cwd: dir,
        encoding: "utf8",
      }
    );
    expect(run.status).toBe(1);
    expect(run.stderr).toMatch(/lowercase/);
  });
});
