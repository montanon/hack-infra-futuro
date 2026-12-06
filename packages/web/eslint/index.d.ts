import type { Linter } from "eslint";

/** The ESLint preset both apps share (ADR-0021). */
export function webConfig(options: {
  root: string;
  structure?: boolean;
  ignores?: string[];
}): Linter.Config[];

/** The cycle check and the folder levels, without type-aware rules. */
export function structureConfig(options: { src: string; project?: string }): Linter.Config[];

/** Keep the design system free of data and app code. */
export function uiOnlyConfig(files: string[], ignores?: string[]): Linter.Config[];
