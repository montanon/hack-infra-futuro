# 0021. Share one frontend foundation between the web apps, and keep each app's src/ in levels
- Status: Accepted
- Date: 2026-12-05
- Linear: HIF-72

- Accepted 2026-12-06 (HIF-186): implemented in `packages/web/` (design system, data layer, `packages/web/eslint/`).
## Context
There are two web apps, `apps/platform/web` and `apps/citizen/web` (ADR-0016). Each had its own
copy of the ESLint, TypeScript, Prettier and Vitest setup, its own lockfile, no shared look and no
agreed folder layout or data-loading pattern. The copies were already identical, so every change
to them had to be made twice, and each new screen invented its own structure. In a hackathon,
several people and agents add screens at once, so drift starts on day one.

ADR-0022 later parked the citizen app in `archive/citizen/`, leaving one web app. The shared
package stays: new screens build on it, and a revived second app reuses it instead of copying.

We want three things from the frontend: anyone can find the code behind a screen, the two apps look
like one product, and the rules hold without tooling that a small team has to keep running.

## Decision
We will build both apps on one shared package, `packages/web` (`@hif/web`), in npm workspaces with
one lockfile at the root:

- **Look:** `tokens.css` is the only place a colour, size, shadow or duration is written as a
  literal (OKLCH colours, light and dark through `light-dark()`, a fluid type scale, motion that
  respects reduced motion). `ui/` holds domain-free components (props only, no data). A test
  fails on a literal colour, length or duration in the package's other stylesheets (angles,
  `fr` and percentages are geometry and allowed); a lint rule keeps `ui/` importing only react
  and its own files. App stylesheets and inline styles are held by review, not by the test.
- **Data:** TanStack Query, with one client setup. `QueryView` renders a query's loading, error
  (with a retry), empty and data states, each distinct, so a failure never renders as empty.
- **Tooling:** the ESLint preset, the Vite and Vitest config, the base `tsconfig` and the test
  setup live in the package; each app's config files are a few lines that extend them. Shared
  tooling versions are declared once, in the package's dependencies.

Inside each app, `src/` has four levels, and imports only go down:

```
main.tsx → app/ → features/<name>/ → @hif/web/ui      side: api/ (generated client), lib/
```

- `app/` holds providers, routing and layout, and composes features. It does not fetch.
- `api/` may use `lib/` helpers; `lib/` imports nothing but itself.
- A feature is entered through `index.ts` (with or without the extension in the import).
- A feature is a folder that others reach only through its `index.ts`. Features do not import
  each other; when two must appear together, `app/` places them side by side.
- Only a feature's data code (`data.ts`, `data.*.ts` or `data/`) imports values from `api/`;
  type-only imports are allowed everywhere.
- Any other folder at the top of `src/` is refused.

The `hif/structure` rule in the shared ESLint preset enforces these rules, and
`import-x/no-cycle` refuses import cycles. Both run in `make check`. A fixture test per rule in
`packages/web/eslint/` proves each one fails with a message that names this ADR.

## Alternatives considered
- **Keep a copy of the setup per app**: cheap today; the copies drift, and a fix lands in one app.
- **A shared package linked with `file:`, no workspaces**: TypeScript and Vite resolve the shared
  code's own imports (react) from the package's folder, which has no `node_modules`; it needs
  path hacks in every config. Workspaces hoist one `node_modules` and solve it once.
- **A built and published package**: a build step and versioning for code only this repository
  uses. The apps compile the package's TypeScript sources directly.
- **Feature-sliced design, generated feature maps, a dependency-cruiser config**: more structure
  than two small apps need for a weekend. The four levels and one lint rule cover the failure we
  expect (features tangled together, fetching scattered through views).
- **A CSS framework or a component library**: fast to start, but the look would be generic and the
  bundle larger; a token file and a dozen components are enough, and both apps own them.

## Consequences
- `npm ci` runs once at the root; the apps no longer have their own lockfiles. A merge that touches
  dependencies conflicts in the root `package-lock.json`: take either side, then `npm install`.
- The web images build from the repository root (`docker build -f apps/<app>/web/Dockerfile .`),
  because they need `packages/web`. Each Dockerfile has its own `.dockerignore`
  (`Dockerfile.dockerignore`).
- A new screen is a new folder in `features/`, plus one line in `app/`. A new component that
  belongs to no domain goes into `packages/web/src/ui/`, with a test.
- The platform app checks the folder levels on new code in `app/` and `features/`. Its older
  `components/`, `map/` and `test/` folders are declared `legacy` (tolerated, unchecked) until
  HIF-78 moves them into `features/`; `legacy` only names folders that already exist, and a new
  one cannot be added without a review of `eslint.config.js`.
- Enforced by: `hif/structure` and `import-x/no-cycle` (ESLint, in `make lint`), the fixture tests
  in `packages/web/eslint/structure.test.ts`, and the token test in `packages/web/src/ui/ui.test.tsx`.
