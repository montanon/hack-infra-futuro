# Style guide

- Status: applied (HIF-97). The tokens live in `packages/web/src/styles/tokens.css`, the only
  place a colour, size or duration is written as a literal (ADR-0021). This file explains them.
- References studied 2026-12-05: Oneleet ([corpus](../../.agents/skills/corpus/references/oneleet.md)),
  [Go Vocal](https://www.govocal.com/en-us) (Belgium), [Omgevingsloket](https://www.omgevingsloket.nl/)
  (Netherlands), [Global Nature Watch](https://www.globalforestwatch.org/map/) (US).
- Hex values are our own, eyeballed from screenshots of those sites. They are not the
  brands' official colours, and we use none of their logos or fonts.

## One app, one style

There is one app (`apps/platform`); the citizen app was deleted (ADR-0022, HIF-80), so there is
one look and no surface switch. The style takes its structure from Oneleet and its tone from Go Vocal:

| From     | We take                                                                                                                            |
| -------- | ---------------------------------------------------------------------------------------------------------------------------------- |
| Oneleet  | White canvas, 1 px hairline grid, dense rows, mono uppercase section labels, tight headlines, icon-tile list rows, one accent      |
| Go Vocal | Deep indigo instead of black, pill buttons, a pale lavender wash for hero, empty and selected states, friendly plain-language copy |

## Principles

1. **Hairlines, not shadows.** Structure comes from 1 px borders (`--color-border`) forming a
   grid. Shadow is only for things floating over the map (`--shadow-float`).
2. **Neutral first, one accent.** Screens are white, gray and deep indigo. The coral accent
   appears once per screen at most: a line, a dot, a mark. It is never small text and never a
   button fill, because it reaches only 3.7:1 on white.
3. **Status is never colour alone.** Every status has a dot or icon and a word.
   Danger is `--color-danger`, never `--color-accent`.
4. **Plain language.** Short sentences, the legal term next to its explanation, dates written
   out ("quedan 12 días").
5. **Loading, error and empty are three screens** (frontend rule 2). An API failure never looks
   like an empty list.

## Colour

Semantic tokens only. The code writes each in OKLCH with a dark value beside the light one (`light-dark()`); the hex here is the light value. Contrast is checked against WCAG 2.2 AA.

| Token                  | Value     | Use                                             | Contrast             |
| ---------------------- | --------- | ----------------------------------------------- | -------------------- |
| `--color-text-strong`  | `#17143f` | Headings                                        | 17.4 on white        |
| `--color-text`         | `#2e2d45` | Body                                            | 13.3                 |
| `--color-text-muted`   | `#5e5d72` | Secondary text, descriptions                    | 6.4                  |
| `--color-text-faint`   | `#757489` | Placeholders, on white only                     | 4.55                 |
| `--color-brand-text`   | `#4b40c0` | Links (`--color-focus` is the same indigo)      | 7.5                  |
| `--color-brand`        | `#1f1a5e` | Primary buttons, selected nav                   | 15.4 with white text |
| `--color-brand-soft`   | `#eeebfa` | Hero, empty state, selected row                 | text 14.8            |
| `--color-accent`       | `#ef4a2b` | Brand mark, one highlight line, dithered corner | 3.7, graphics only   |
| `--color-border`       | `#e7e7ec` | Hairlines                                       | decorative           |
| `--color-border-input` | `#8e8da3` | Inputs, checkboxes                              | 3.2                  |

Status pairs (text on tint, all above 5.7:1): success `#126b43`, warning `#8a4b00`,
danger `#b42318`, info `#1b4fbf`.

SEIA stage and outcome colours are **not defined here**. They must come from the verified state
machine of ADR-0018: each state maps to one of the four statuses or a neutral for "not started",
so a stage added later does not need a new colour.

## Type

- **Inter** (variable) for everything, **JetBrains Mono** for labels. Both are open source;
  install with `@fontsource-variable/inter` and `@fontsource-variable/jetbrains-mono` so nothing
  loads from a third-party CDN.
- **Display:** 36-56 px, weight 500, tracking `-0.03em`, line height 1.1. A headline may break
  into two lines, the second in `--color-text-muted` (Oneleet's home).
- **Section label:** mono, 12 px, uppercase, tracking `0.06em`, in a bordered tab (the
  COMPLIANCE and SECURITY tabs on Oneleet's home). Use for table titles, panel headers, map legends.
- **Body:** 14 px, line height 1.5, never below 12 px. Copy in empty states and onboarding may use 16 px.
- Interface language is Spanish (`<html lang="es">`). Numbers and dates use `es-CL`.

## Layout

- Screens are full width with a top bar, a main area and a side-panel slot (HIF-84). Marketing
  or onboarding pages sit in a centred column of at most 1232 px with hairlines at its edges.
- Space comes from the 4 px scale in `packages/web/src/styles/tokens.css`. Sections are separated by hairlines or 48-64 px,
  not by coloured blocks.
- Breakpoints: 640 and 1024 px.

## Components

Each one reads tokens only. Most already exist or are planned in `@hif/web/ui` (HIF-72, HIF-84);
this table says how they should look.

| Component                   | Spec                                                                                                                                                                                                      |
| --------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| **Button**                  | Pill. Primary: `--color-brand` fill, white text, hover `--color-brand-hover`. Secondary: white, 1 px `--color-border-strong`. Ghost: text only. Optional trailing arrow icon. Height `--size-control-md`. |
| **List row**                | Icon tile (32 px, `--color-surface-sunken`, 1 px border, `--radius-sm`), title in `--color-text-strong`, description in muted, trailing arrow. Rows separated by hairlines.                               |
| **Section label**           | The mono tab described under Type.                                                                                                                                                                        |
| **Status badge**            | Pill, status text on its tint, with a 6 px dot. Label always present.                                                                                                                                     |
| **Table**                   | Hairline rows, no zebra, sticky header in `--color-surface-sunken`, 13 px, number columns right-aligned. A row opens the side panel, not a new page.                                                      |
| **Stage tracker**           | The expediente's stages as a horizontal stepper: done = filled indigo dot, current = indigo ring with label, upcoming = gray ring. Dates under each stage. Replaces Oneleet's "Journey".                  |
| **Deadline banner**         | For legal windows (PAC). A pill with days left and the end date, `--color-warning` under 7 days. Always shows the date as text, not only a countdown.                                                     |
| **Card**                    | White, 1 px border, `--radius-md`, no shadow.                                                                                                                                                             |
| **Input**                   | `--size-control-md`, 1 px `--color-border-input`, visible label above, error text below with an icon.                                                                                                     |
| **Loading / error / empty** | Loading: skeleton rows in `--color-surface-sunken`. Error: danger-tinted panel with the reason and a retry button. Empty: one sentence and the next action, on `--color-brand-soft`.                      |
| **Map panel**               | Light card (`--color-bg`, hairline, `--shadow-float`) floating over the map: layer list on the left, details on the right, time slider along the bottom. Structure from Global Nature Watch.              |

## Map

The Chile map keeps its dark basemap (it makes status colours readable and suits the globe
view). Only the chrome around it is light. Project markers use the four status colours with
a white 1.5 px outline so they hold up on dark terrain. Clusters use `--color-brand`.

## Decoration

- A dithered pixel gradient in `--color-accent` at 10-20 % opacity, in one corner of a hero or
  empty state (Oneleet's home). Never behind text smaller than 24 px.
- Hero and empty states: lavender wash plus one flowing line in the accent colour (Go Vocal),
  as a background SVG.
- No stock photos of people. Photographs of the place (a comuna, a coast) are fine.

## Accessibility

- AA contrast for all text and 3:1 for icons, borders of controls and focus rings.
- One focus style, `:focus-visible` with a 2 px indigo outline (in `packages/web/src/styles/tokens.css`).
- `prefers-reduced-motion` zeroes the duration tokens; map fly-to animations must read them.
- Text zooms to 200 % without loss; no information in colour alone.

## Using it

1. Load `@hif/web/styles.css` once in `main.tsx` (the platform app does).
2. Read tokens through `var(--…)`. A colour, length or duration literal in `packages/web`'s
   stylesheets fails `ui.test.tsx`; the app's own CSS is held by review.
3. Change a token value in `tokens.css`, never inline in a component. Changing the accent or the
   primary colour goes through a PR.
4. The system theme picks light or dark; set `data-theme` on `<html>` to force one.

Open decisions for the team: the final accent and primary colours, and whether to adopt a
component library (such as shadcn/ui or Radix) for the pieces still missing.
