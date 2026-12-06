#!/usr/bin/env node
// `npm run new:feature <name>` (HIF-84): writes src/features/<name>/ with a screen, its data hook,
// its entry and a passing test, already following the folder levels of ADR-0021.
import fs from "node:fs";
import path from "node:path";

import prettier from "prettier";

const NAME = /^[a-z][a-z0-9]*(-[a-z0-9]+)*$/;

/** @param {string} name */
function check(name) {
  if (!NAME.test(name)) {
    throw new Error(
      `"${name}" is not a feature name: use lowercase words joined by hyphens, like "proyectos" or "permisos-sectoriales".`
    );
  }
}

/** @param {string} name */
const words = (name) => name.split("-");

/** "permisos-sectoriales" → "PermisosSectoriales" */
/** @param {string} name */
const pascal = (name) =>
  words(name)
    .map((w) => w.charAt(0).toUpperCase() + w.slice(1))
    .join("");

/** "permisos-sectoriales" → "Permisos sectoriales" */
/** @param {string} name */
const label = (name) => {
  const text = words(name).join(" ");
  return text.charAt(0).toUpperCase() + text.slice(1);
};

/**
 * The files of a new feature, by file name.
 * @param {string} name
 * @returns {Record<string, string>}
 */
export function featureFiles(name) {
  check(name);
  const Screen = `${pascal(name)}Screen`;
  const hook = `use${pascal(name)}`;
  const query = `${name.replace(/-([a-z0-9])/g, (_, c) => String(c).toUpperCase())}Query`;
  const title = label(name);
  return {
    "index.ts": `// The feature's only entry: app/ imports it from here (ADR-0021).
export { ${Screen} } from "./${Screen}";
`,
    "data.ts": `// The feature's data: the only file here that may call @/api (ADR-0021).
import { queryOptions, useQuery } from "@hif/web/query";

export interface Row {
  id: string;
  name: string;
}

// Sample rows until the endpoint exists. Then call a function of @/api/client in queryFn, e.g.
// \`queryFn: () => listProjects()\`, and type Row from the generated schema.
const SAMPLE: Row[] = [
  { id: "1", name: "Primer registro" },
  { id: "2", name: "Segundo registro" },
];

export const ${query} = queryOptions({
  queryKey: ["${name}"],
  queryFn: () => Promise.resolve(SAMPLE),
});

export function ${hook}() {
  return useQuery(${query});
}
`,
    [`${Screen}.tsx`]: `import { QueryView } from "@hif/web/query";
import { Heading, Stack, Table, Text } from "@hif/web/ui";

import { ${hook} } from "./data";

const COLUMNS = [{ key: "name", header: "Nombre", render: (row: { name: string }) => row.name }];

export function ${Screen}() {
  const query = ${hook}();
  return (
    <Stack gap={6}>
      <Stack gap={2}>
        <Heading level={1}>${title}</Heading>
        <Text tone="muted">Describe aquí qué muestra esta pantalla.</Text>
      </Stack>
      <QueryView query={query} isEmpty={(rows) => rows.length === 0}>
        {(rows) => (
          <Table caption="${title}" columns={COLUMNS} rows={rows} rowKey={(row) => row.id} />
        )}
      </QueryView>
    </Stack>
  );
}
`,
    [`${Screen}.test.tsx`]: `import { renderWithQuery } from "@hif/web/testing";
import { screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { ${Screen} } from "./${Screen}";

// Once data.ts calls the API, mock it here: vi.mock("@/api/client", () => ({ ... })), and add
// a test for the error and the empty state.
describe("${Screen}", () => {
  it("shows its rows", async () => {
    renderWithQuery(<${Screen} />);
    expect(screen.getByRole("heading", { name: "${title}" })).toBeInTheDocument();
    expect(await screen.findByRole("table", { name: "${title}" })).toBeInTheDocument();
  });
});
`,
  };
}

/**
 * The entry to add to src/app/screens.tsx, formatted with the Prettier config that applies at
 * `where`, so pasting it leaves the file formatted.
 * @param {string} name
 * @param {string} [where]
 */
export async function screenEntry(
  name,
  where = path.join(process.cwd(), "src", "app", "screens.tsx")
) {
  check(name);
  const entry = `{ id: "${name}", label: "${label(name)}", view: lazy(() => import("@/features/${name}").then((m) => ({ default: m.${pascal(name)}Screen }))) },`;
  const options = (await prettier.resolveConfig(where)) ?? {};
  const list = await prettier.format(`const SCREENS = [\n${entry}\n];\n`, {
    ...options,
    parser: "typescript",
  });
  return list.slice(list.indexOf("\n") + 1, list.lastIndexOf("];")).trimEnd();
}

/**
 * Writes src/features/<name>/ under the given src folder; refuses to overwrite.
 * @param {string} src
 * @param {string} name
 */
export function writeFeature(src, name) {
  const files = featureFiles(name);
  const dir = path.join(src, "features", name);
  if (fs.existsSync(dir)) throw new Error(`${path.relative(process.cwd(), dir)} already exists.`);
  fs.mkdirSync(dir, { recursive: true });
  for (const [file, text] of Object.entries(files)) fs.writeFileSync(path.join(dir, file), text);
  return dir;
}

// Run as a command, also through the symlink npm puts in node_modules/.bin.
const invoked = process.argv[1];
if (invoked && fs.realpathSync(invoked) === fs.realpathSync(import.meta.filename)) {
  const name = process.argv[2] ?? "";
  try {
    check(name);
    if (!fs.existsSync(path.join(process.cwd(), "src", "app", "screens.tsx"))) {
      throw new Error(
        "Run this in the app's folder (the one with src/app/screens.tsx), e.g. apps/platform/web."
      );
    }
    const dir = writeFeature(path.join(process.cwd(), "src"), name);
    console.log(`Created ${path.relative(process.cwd(), dir)}/. Add this entry to SCREENS in src/app/screens.tsx:

${await screenEntry(name)}

Then fill in data.ts and the screen, and run npm test.`);
  } catch (error) {
    console.error(error instanceof Error ? error.message : error);
    process.exit(1);
  }
}
