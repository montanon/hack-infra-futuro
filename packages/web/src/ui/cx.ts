/** Join class names, skipping empty ones. */
export function cx(...names: (string | false | null | undefined)[]): string {
  return names.filter(Boolean).join(" ");
}

/** The space scale of tokens.css: a gap or padding is always one of these steps. */
export type Space = 0 | 1 | 2 | 3 | 4 | 5 | 6 | 8 | 10 | 12 | 16 | 24;

export const space = (step: Space) => `var(--space-${String(step)})`;

/** The status hues every tone-aware component shares. */
export type Tone = "neutral" | "brand" | "info" | "success" | "warning" | "danger";

/** Whether a slot was given something to render: null, false and undefined render nothing. */
export const isShown = (node: unknown) => node !== undefined && node !== null && node !== false;
