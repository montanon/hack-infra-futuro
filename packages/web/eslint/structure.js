// The `hif/structure` ESLint rule: the folder levels of a web app's src/ (ADR-0021).
//
//   main.tsx → app/ → features/<name>/ → @hif/web/ui        side: api/, lib/
//
// - Every file lives in a level: app/, features/<name>/, api/ or lib/ (plus main.tsx and *.d.ts).
// - Imports go down only: lib/ and api/ import no app code; features/ never import app/.
//   api/ may use lib/ helpers; lib/ is the bottom and imports only itself.
// - Features do not import each other; app/ composes them.
// - Code outside a feature reaches it only through its index.ts.
// - Only a feature's data code (data.ts, data.*.ts or data/) imports values from api/.
//   Type-only imports from api/ are allowed everywhere.
// - Folders listed in the `legacy` option are tolerated and not checked, until they move into
//   the levels; new code may import them meanwhile.
import path from "node:path";

const LEVELS = new Set(["app", "features", "api", "lib"]);
const ROOT_FILES = new Set(["main.tsx", "main.ts"]);
const ADR = "(ADR-0021)";

/** @typedef {{ level: string, feature?: string, rest: string[] }} Place */

/**
 * Where a file sits in src/, or null when it is outside src/.
 * @param {string} src absolute path of the app's src/
 * @param {string} file absolute path
 * @returns {Place | null}
 */
export function place(src, file) {
  const rel = path.relative(src, file);
  if (rel.startsWith("..") || path.isAbsolute(rel)) return null;
  const parts = rel.split(path.sep);
  const [top = "", ...rest] = parts;
  if (rest.length === 0) return { level: ROOT_FILES.has(top) ? "main" : "root", rest: [top] };
  if (top === "features") {
    const [feature = "", ...inner] = rest;
    return inner.length === 0
      ? { level: "features", rest }
      : { level: "features", feature, rest: inner };
  }
  return { level: top, rest };
}

/** @param {string[]} rest the path inside a feature */
function isEntry(rest) {
  return rest.length === 1 && /^index(\.tsx?)?$/.test(rest[0] ?? "");
}

/** @param {string[]} rest the path inside a feature */
function isDataCode(rest) {
  const [first = ""] = rest;
  return first === "data" ? rest.length > 1 : /^data(\.[\w-]+)*\.tsx?$/.test(first);
}

/**
 * Resolve an import to an absolute path when it points into src/ (`@/…` or relative).
 * @param {string} src
 * @param {string} file
 * @param {string} spec
 */
function resolve(src, file, spec) {
  if (spec.startsWith("@/")) return path.join(src, spec.slice(2));
  if (spec.startsWith(".")) return path.resolve(path.dirname(file), spec);
  return null;
}

/** A directory import (`@/features/x`) means its index file. */
function asFile(/** @type {Place} */ to) {
  if (to.level === "features" && to.feature === undefined && to.rest.length === 1) {
    return { level: "features", feature: to.rest[0], rest: ["index.ts"] };
  }
  if (to.level === "features" && to.feature !== undefined && to.rest.length === 0) {
    return { ...to, rest: ["index.ts"] };
  }
  return to;
}

const DOWN = {
  main: new Set(["app"]),
  app: new Set(["app", "features", "lib", "api"]),
  features: new Set(["features", "lib", "api"]),
  api: new Set(["api", "lib"]),
  lib: new Set(["lib"]),
};

/**
 * @param {Place} from
 * @param {Place} to
 * @param {boolean} typeOnly
 * @returns {{ messageId: string, data: Record<string, string> } | null}
 */
export function check(from, to, typeOnly) {
  const allowed = DOWN[/** @type {keyof typeof DOWN} */ (from.level)];
  if (allowed && !allowed.has(to.level) && LEVELS.has(to.level)) {
    return { messageId: "upward", data: { from: from.level, to: to.level } };
  }
  if (to.level === "features" && to.feature !== undefined) {
    if (from.level === "features" && from.feature !== to.feature) {
      return { messageId: "featureIsolation", data: { from: from.feature ?? "", to: to.feature } };
    }
    if (from.feature !== to.feature && !isEntry(to.rest)) {
      return { messageId: "featureEntry", data: { to: to.feature } };
    }
  }
  if (to.level === "api" && from.level !== "api" && !typeOnly) {
    const inData = from.level === "features" && from.feature !== undefined && isDataCode(from.rest);
    if (!inData) return { messageId: "apiOutsideData", data: {} };
  }
  return null;
}

/** @type {import("eslint").Rule.RuleModule} */
export const structureRule = {
  meta: {
    type: "problem",
    docs: { description: "Keep a web app's src/ in its levels (ADR-0021)." },
    schema: [
      {
        type: "object",
        properties: {
          src: { type: "string" },
          legacy: { type: "array", items: { type: "string" } },
        },
        required: ["src"],
        additionalProperties: false,
      },
    ],
    messages: {
      unknownLevel: `src/{{name}} is not a level: put code in app/, features/<name>/, api/ or lib/ ${ADR}.`,
      upward: `{{from}}/ must not import {{to}}/: imports go down main → app → features → lib/api ${ADR}.`,
      featureIsolation: `features/{{from}} imports features/{{to}}: features do not import each other; compose them in app/ ${ADR}.`,
      featureEntry: `Import features/{{to}} through its index.ts, not its inner files ${ADR}.`,
      apiOutsideData: `Only a feature's data code (data.ts or data/) calls src/api; move the call there (type-only imports are fine) ${ADR}.`,
    },
  },
  create(context) {
    const { src, legacy = [] } = /** @type {{ src: string, legacy?: string[] }} */ (
      context.options[0]
    );
    // A legacy entry may only name an old folder: declaring a level legacy would switch it off.
    for (const folder of legacy) {
      if (LEVELS.has(folder) || folder === "main" || folder === "root") {
        throw new Error(`hif/structure: "${folder}" is a level and cannot be legacy ${ADR}.`);
      }
    }
    const from = place(src, context.filename);
    if (from === null || legacy.includes(from.level)) return {};
    const name = from.rest[0] ?? "";

    /** @param {import("estree").Node} node @param {unknown} source @param {boolean} typeOnly */
    const visit = (node, source, typeOnly) => {
      if (typeof source !== "string") return;
      const target = resolve(src, context.filename, source);
      if (target === null) return;
      const to = place(src, target);
      if (to === null) return;
      const problem = check(from, asFile(to), typeOnly);
      if (problem) context.report({ node, ...problem });
    };

    return {
      Program(node) {
        const loose = from.level === "features" && from.feature === undefined;
        const ok =
          (LEVELS.has(from.level) && !loose) ||
          from.level === "main" ||
          (from.level === "root" && name.endsWith(".d.ts"));
        if (!ok) {
          const rel = path.relative(src, context.filename).split(path.sep);
          context.report({
            node,
            messageId: "unknownLevel",
            data: { name: (loose ? rel.slice(0, 2) : rel.slice(0, 1)).join("/") },
          });
        }
      },
      ImportDeclaration(node) {
        const typeOnly =
          /** @type {{ importKind?: string }} */ (node).importKind === "type" ||
          (node.specifiers.length > 0 &&
            node.specifiers.every(
              (s) => /** @type {{ importKind?: string }} */ (s).importKind === "type"
            ));
        visit(node, node.source.value, typeOnly);
      },
      ExportNamedDeclaration(node) {
        if (node.source) {
          const typeOnly =
            /** @type {{ exportKind?: string }} */ (node).exportKind === "type" ||
            (node.specifiers.length > 0 &&
              node.specifiers.every(
                (s) => /** @type {{ exportKind?: string }} */ (s).exportKind === "type"
              ));
          visit(node, node.source.value, typeOnly);
        }
      },
      ExportAllDeclaration(node) {
        visit(
          node,
          node.source.value,
          /** @type {{ exportKind?: string }} */ (node).exportKind === "type"
        );
      },
      ImportExpression(node) {
        if (node.source.type === "Literal") visit(node, node.source.value, false);
      },
    };
  },
};

export const structurePlugin = { rules: { structure: structureRule } };
