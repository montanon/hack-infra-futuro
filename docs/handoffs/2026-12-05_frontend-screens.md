# Hand-off: the platform app is ready for screens (2026-12-05 23:55)

For Alonso, who owns the frontend from here.

## State

Branch `feat/hif-84-screen-ready`, PR #73 (HIF-84), base `seba`, on top of #59 (HIF-72, merged).
Which screens to build is not decided; this is the ground to build any of them on.

- **The screen list** is `apps/platform/web/src/app/screens.tsx`: one entry per screen, in the
  order of the top bar. The screen on show is `?screen=<id>` in the address, so reload, shared
  links and Back work; an unknown id opens the first screen. No router.
- **The frame** is `src/app/App.tsx`: shared styles, `QueryProvider`, `AppShell` (top bar with the
  screen list and a theme toggle), and the screen on show. It composes features and never fetches.
- **The map** is the first screen, `src/features/map/MapScreen.tsx`. Its parts still live in
  `src/components/` and `src/map/`, declared `legacy` in `eslint.config.js` (unchecked) until
  HIF-78 moves them into `features/`.
- **The gallery** at `?screen=galeria` (dev builds only) shows every component in light and dark.

## How to add a screen

In `apps/platform/web` (the full guide is `packages/web/README.md`):

1. `npm run new:feature proyectos`: writes `src/features/proyectos/` (`index.ts`, `data.ts`,
   `ProyectosScreen.tsx`, a passing test) and prints the entry for the screen list.
2. Paste that entry into `SCREENS` in `src/app/screens.tsx`.
3. Load real data in `data.ts`, build the view from `@hif/web/ui`, cover error and empty states
   in the test.

## Where the data layer is

- HTTP only through `src/api/client.ts` (`openapi-fetch`, typed from `src/api/schema.gen.ts`).
  After a backend API change: `make gen-api`, never hand-edit the schema.
- Queries are TanStack Query from `@hif/web/query` (`queryOptions`, `useQuery`, `useMutation`),
  in each feature's `data.ts`; only that file may import values from `@/api`.
- Render a query with `QueryView`: loading, error with retry, empty and data, each distinct.
- Tests: `renderWithQuery` from `@hif/web/testing`, and `vi.mock("@/api/client", ...)`.

## Open PRs and issues

| PR / issue | State | What is left |
|---|---|---|
| #73 / HIF-84 | Review fixes in; CI running | `pr.sh ready 73`, then a person merges into `seba` |
| HIF-78 | Backlog, assigned to Alonso | Move `components/` and `map/` into `features/`, then drop `legacy` |
| #70 / HIF-81 | Draft (data-repository) | Its page goes in as a feature plus one `screens.tsx` entry, not an edit to `App.tsx` |
| #74 | Release `seba` → `dev` | A person merges after the `dev` sync |

## Decisions made

- One shared package, `packages/web`, for tokens, components, data layer and lint (ADR-0021).
- Only the platform app runs; citizen is parked in `archive/citizen/` (ADR-0022).
- Screens are addressed by `?screen=<id>` instead of a router library (HIF-84 out of scope).
- The kit's text is Spanish; screen ids are Spanish too (`mapa`, `galeria`).

## Next steps

1. `cd apps/platform/web && npm run dev`, open `http://localhost:5173/?screen=galeria`.
2. When a screen is chosen: `npm run new:feature <name>` and follow the printed line.

## Traps

- A literal colour, size or duration outside `packages/web/src/styles/tokens.css` fails
  `ui.test.tsx`; add a token instead.
- `Button` defaults to `secondary`; pass `variant="primary"` for the main action.
- A new component that belongs to no screen goes into `packages/web/src/ui/`, with a test; one
  tied to a screen stays in its feature. Features never import each other.
- `npm install` may skip linking the `hif-new-feature` command in an existing checkout; `npm ci`
  at the root links it.
- The `legacy` list in `eslint.config.js` refuses level names (`app`, `features`, `api`, `lib`):
  it is for old folders only, and should shrink to nothing with HIF-78.
