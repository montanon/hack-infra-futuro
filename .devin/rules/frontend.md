---
trigger: glob
globs:
  - "apps/platform/web/**"
  - "packages/web/**"
---
<!-- Generated from .agents/rules/frontend.md by `make sync-agents`. Edit the source. -->
# Frontend rules

The web app (`apps/platform/web`) builds on the shared package `packages/web` (`@hif/web`), in one
npm workspace at the root (ADR-0021). Run `npm ci` once, at the root.

1. **Levels in `src/`, imports go down only:** `main.tsx` → `app/` → `features/<name>/` →
   `@hif/web/ui`; `api/` and `lib/` to the side (`api/` may use `lib/`). A new screen is a folder in `features/` and one
   entry in `app/screens.tsx`: `npm run new:feature <name>` writes the folder (see
   `packages/web/README.md`). No other top-level folder, except those the app's
   `eslint.config.js` declares `legacy` until they move. ESLint (`hif/structure`) refuses a break and names
   the rule.
2. **A feature is reached only through its `index.ts`**, and features do not import each other:
   `app/` composes them.
3. **HTTP only through `src/api/client.ts`**, typed from the backend's OpenAPI schema; never
   hand-write an API type. **Only a feature's data code** (`data.ts` or `data/`) imports values
   from `api/`, as TanStack Query hooks (`queryOptions` + `useQuery` from `@hif/web/query`).
   Type-only imports from `api/` are fine anywhere.
4. **Four states, four screens:** render a query with `QueryView` (loading, error with retry,
   empty, data). An API failure must never render as an empty list.
5. **Look from the design system:** build screens from `@hif/web/ui` (layout, text, `Table`,
   `Card`, `Stat`, `Panel`, `Tabs`, fields, states; all shown at `?screen=galeria` in dev). Style with
   tokens (`var(--…)` from `tokens.css`), never a raw colour, size or duration. A component that
   belongs to no domain goes into `packages/web/src/ui/`, with a test; `ui/` takes props only and
   imports nothing but react and its own files.
6. Strict TypeScript: no `any`, no non-null `!` outside tests, exhaustive `switch` on unions.
   Components stay under 300 lines and complexity 10 (lint errors).
7. Import with the `@/` alias inside an app; type-only imports use `import type`.
8. Test a feature with `renderWithQuery` from `@hif/web/testing`, mocking `@/api/client`.
9. Before pushing: `npm run lint && npm run typecheck && npm test` in the workspace you changed
   (`apps/platform/web` or `packages/web`), or `make check`.
