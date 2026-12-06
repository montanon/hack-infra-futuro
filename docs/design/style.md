# Style guide

- Status: applied (HIF-97). The tokens live in `packages/web/src/styles/tokens.css`, the only
  place a colour, size or duration is written as a literal (ADR-0021). This file explains them.
- Model: [Go Vocal](https://www.govocal.com/en-us) (Belgium), a civic participation platform.
  Its colours and font were read from its public stylesheet on 2026-12-06. We use none of its
  logos, images or copy. Its font, Chivo, is open source (OFL-1.1).
- Other references studied on 2026-12-05 and not used for the look: Oneleet
  ([corpus](../../.agents/skills/corpus/references/oneleet.md)),
  [Omgevingsloket](https://www.omgevingsloket.nl/) (Netherlands), and
  [Global Nature Watch](https://www.globalforestwatch.org/map/) (US), whose map panel layout we follow.

## One app, one style

There is one app (`apps/platform`). The citizen app was deleted (ADR-0022, HIF-80), so there is
one look for every screen, and it is Go Vocal's: a pale lilac page, navy headlines in a light
weight, purple body text, soft navy-tinted shadows, and one cherry accent.

## Principles

1. **Calm and light.** Lilac surfaces, light headline weights, generous space. Structure comes
   from soft cards (white, lilac hairline, `--shadow-sm`), not from heavy borders.
2. **Navy acts, cherry marks.** Navy (`--color-brand`) fills primary buttons and selected states.
   Cherry (`--color-accent`) marks things at most once per area: the line under the product name,
   the selected tab's underline. It reaches 3.5:1 on white, so it is never small text and never
   a button fill.
3. **Status is never colour alone.** Every status has a dot or icon and a word. Danger is
   `--color-danger`, never `--color-accent`.
4. **Plain language.** Short sentences, the legal term next to its explanation, dates written
   out ("quedan 12 días").
5. **Loading, error and empty are three screens** (frontend rule 2). An API failure never looks
   like an empty list.

## Colour

Semantic tokens only. The code writes each in OKLCH, with a dark value beside the light one
(`light-dark()`). The hex below is the light value, taken from Go Vocal's stylesheet. Contrast is
checked against WCAG 2.2 AA in both themes.

| Token                                  | Hex (Go Vocal name)   | Use                                                         | Contrast           |
| -------------------------------------- | --------------------- | ----------------------------------------------------------- | ------------------ |
| `--color-text-strong`, `--color-brand` | `#1e155d` (blue)      | Headings, primary buttons, selected nav                     | 15.9 on white      |
| `--color-text`, `--color-brand-text`   | `#43369b` (purple-2)  | Body text, links, primary button hover                      | 9.4                |
| `--color-text-muted`                   | `#675bb4` (purple-1)  | Secondary text, labels, italic emphasis                     | 5.6; 4.7 on lilac  |
| `--color-bg`                           | `#faf9fd` (lilac-50)  | Page                                                        |                    |
| `--color-surface-sunken`               | `#f4f3fc` (lilac-100) | Table header, hover, skeleton                               |                    |
| `--color-brand-soft`, `--color-border` | `#eae8f8` (lilac-200) | Secondary button, selected row, empty state, hairlines      |                    |
| `--color-border-strong`                | `#d5d1f1` (lilac-400) | Button and badge outlines                                   | decorative         |
| `--color-border-input`                 | `#8b80d6`             | Inputs, checkboxes (our value, darker than the lilac scale) | 3.4                |
| `--color-accent`                       | `#ff3e52` (cherry)    | The one mark per area                                       | 3.5, graphics only |
| `--color-highlight`                    | `#ffbe00` (yellow)    | Graphics on navy                                            | 9.6 on navy        |

Status pairs (text on tint, all above 5.5:1) are ours, since Go Vocal has none: success `#126b43`,
warning `#8a4b00`, danger `#b42318`, info `#1b4fbf`.

Go Vocal has no dark theme. Ours keeps the same hues on a deep navy page; the theme toggle (HIF-84)
switches it.

SEIA stage and outcome colours are **not defined here**. They must come from the verified state
machine of ADR-0018: each state maps to one of the four statuses or a neutral for "not started",
so a stage added later does not need a new colour.

## Type

- **Chivo** (variable, roman and italic) for everything, from `@fontsource-variable/chivo`, so
  nothing loads from a third-party CDN. Numbers and code use the system monospace.
- **Display:** 36-56 px, weight 200, navy. An `<em>` inside a heading is set in purple italic,
  as Go Vocal writes "Where governments _build trust_ through participation".
- **Headings:** weight 300, navy.
- **Body:** 16 px, weight 350, line height 1.5, purple-2. Go Vocal uses 300; we go slightly
  heavier because the map panels set text at 12-14 px. Never below 12 px.
- **Label:** uppercase, 12 px, weight 500, tracking `0.04em`. As an eyebrow it sits in a white pill
  with a lilac outline (Go Vocal's "COMMUNITY ENGAGEMENT PLATFORM" badge). Table headers and map
  legends use the same type without the pill.
- Interface language is Spanish (`<html lang="es">`). Numbers and dates use `es-CL`.

## Shape, space, elevation

- Corners: 10 px for buttons and inputs (`--radius-md`), 15 px for cards (`--radius-lg`), 20 px for
  large containers (`--radius-xl`), pills for badges and nav links.
- Space comes from the 4 px scale in `tokens.css`.
- Shadows are navy-tinted and soft: `--shadow-sm` (0 4 16, 10 %) for cards and map panels,
  `--shadow-lg` (0 24 48, 12 %) for hover and side panels. The primary button has a faint
  cherry glow (`--shadow-brand`), as Go Vocal's "Schedule a demo" button does.

## Components

All in `@hif/web/ui`; each reads tokens only.

| Component   | Look                                                                                                                    |
| ----------- | ----------------------------------------------------------------------------------------------------------------------- |
| Button      | Primary: navy fill, white text, purple-2 on hover. Secondary: lilac fill and outline, navy text. Ghost: text only.      |
| Eyebrow     | White pill, lilac outline, uppercase label type.                                                                        |
| Heading     | Light navy; `<em>` in purple italic.                                                                                    |
| Card, Stat  | White, lilac hairline, `--radius-lg`, `--shadow-sm`; an interactive card lifts to `--shadow-lg`.                        |
| Badge       | Pill, status text on its tint, with a dot. Label always present.                                                        |
| App shell   | Translucent white top bar; the product name underlined in cherry; nav links in purple, the current one in a lilac pill. |
| Tabs        | Purple labels; the selected one navy with a cherry underline.                                                           |
| Table       | Lilac header row in label type, hairline rows, lilac hover on actionable rows.                                          |
| Input       | 10 px corners, `--color-border-input` outline, navy text, purple focus ring.                                            |
| Empty state | Lilac fill, one sentence and the next action.                                                                           |
| Map panels  | White translucent cards with a lilac hairline and `--shadow-float`, floating over the dark map.                         |

Still to build: a stage tracker for the expediente and a deadline banner for participation windows.

## Map

The Chile map keeps its dark basemap, which makes status colours readable and suits the globe view.
Only the panels around it are light. Clusters use `--color-brand`.

## Accessibility

- AA contrast for all text and 3:1 for icons, control borders and focus rings, in both themes.
- One focus style: `:focus-visible` with a 3 px purple outline.
- `prefers-reduced-motion` zeroes the duration tokens; map fly-to animations must read them.
- Text zooms to 200 % without loss; no information in colour alone.

## Using it

1. `@hif/web/styles.css` is loaded once, in `main.tsx`.
2. Read tokens through `var(--…)`. A colour, length or duration literal in `packages/web`'s
   stylesheets fails `ui.test.tsx`; the app's own CSS is held by review.
3. Change a value in `tokens.css`, never inline in a component.
4. The system theme picks light or dark; `data-theme` on `<html>` forces one.
