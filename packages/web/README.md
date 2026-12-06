# @hif/web

The frontend foundation the platform app builds on (ADR-0021): design tokens and components
(`@hif/web/ui`), the data layer (`@hif/web/query`), test helpers (`@hif/web/testing`), and the
shared ESLint, TypeScript and Vite setup. Run `npm ci` once, at the repository root.

## Build a screen in five steps

In `apps/platform/web`:

1. **Scaffold it.** `npm run new:feature proyectos` writes `src/features/proyectos/` with
   `index.ts`, `data.ts`, `ProyectosScreen.tsx` and a passing test. Names are lowercase words
   joined by hyphens.
2. **List it.** Paste the entry the command prints into `SCREENS` in `src/app/screens.tsx`. The
   screen then appears in the top bar and opens at `?screen=proyectos`. Add `bleed: true` for a
   screen that fills the area edge to edge, like the map.
3. **Load its data in `data.ts`.** Replace the sample rows with a call from `@/api/client`
   (`queryFn: () => listProjects()`), typed from the generated schema. Only `data.ts` (or a
   `data/` folder) may import values from `@/api`.
4. **Build the view from `@hif/web/ui`.** Render the query with `QueryView`: it shows loading,
   error with a retry, empty and data, each distinctly. Open `?screen=galeria` in `npm run dev`
   to see every component in both themes. For a list with a detail beside it, use `SplitView`
   with a `Panel`.
5. **Test it.** Render with `renderWithQuery`, mock `@/api/client` with `vi.mock`, and cover
   the error and empty states as well as the data. Then run `make check` from the root.

## What the kit has

| Need                      | Use                                                             |
| ------------------------- | --------------------------------------------------------------- |
| Frame, screen list, theme | `AppShell`, `Nav`, `ThemeToggle` (already in `src/app/App.tsx`) |
| Layout                    | `Page`, `Stack`, `Grid`, `SplitView`                            |
| Text                      | `Heading`, `Text`, `Eyebrow`, `VisuallyHidden`                  |
| Records                   | `Table`, `Card`, `Stat`, `Badge`                                |
| Detail and sections       | `Panel`, `Tabs`                                                 |
| Input                     | `TextInput`, `Select`, `Button`                                 |
| States                    | `QueryView`, `Skeleton`, `Spinner`, `EmptyState`, `Notice`      |

A component that belongs to no domain goes into `src/ui/` here, with a test, and styles only
from tokens (`var(--…)` from `src/styles/tokens.css`); a literal colour, size or duration
anywhere else fails `ui.test.tsx`. A component tied to one screen stays in its feature.

## The folder rule

ESLint's `hif/structure` keeps each app's `src/` in levels that import downward only:
`main.tsx` → `app/` → `features/<name>/` → `@hif/web/ui`, with `api/` and `lib/` to the side.
A feature is reached only through its `index.ts`, and features never import each other. Folders
an app declares as `legacy` in its `eslint.config.js` are tolerated, unchecked, until they move
into the levels: in the platform app, the map's `components/`, `map/` and `test/` (HIF-78).
