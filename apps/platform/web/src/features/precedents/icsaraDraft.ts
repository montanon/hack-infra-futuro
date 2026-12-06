// The evaluador's ICSARA draft (HIF-257): which open topics carry a proposed observation, in
// what order (precedent weight only, never the titular's answers), the evaluador's choices on
// each, and the numbered text to copy. Pure logic plus a small localStorage-backed hook.
import { useCallback, useState } from "react";

import type { Chapter, Finding, PrecedentsFixture } from "./types";

export const ICSARA_DRAFT_SLOT = "hif.precedentes.icsara-draft.v1";

/**
 * What the evaluador did with one proposed observation; absent means undecided. "pendiente" is an
 * undecided proposal the evaluador edited: the edit is kept, nothing is included.
 */
export interface DraftChoice {
  state: "incluida" | "descartada" | "pendiente";
  /** The evaluador's edited text; absent keeps the agent's draft. */
  text?: string;
}

export type DraftChoices = Record<string, DraftChoice>;

export interface DraftChapter {
  chapter: Chapter;
  /** Open findings with a proposed observation, heaviest precedent weight first. */
  findings: Finding[];
}

/** Open (parcial / no_encontrado) findings that carry a draft. */
export const hasDraft = (f: Finding): boolean =>
  f.status !== "cubierto" && typeof f.icsara_draft === "string" && f.icsara_draft.trim() !== "";

/** Chapters ordered by precedent weight (then number); cards by finding weight (then id). */
export function draftChapters(fixture: PrecedentsFixture): DraftChapter[] {
  return fixture.chapters
    .map((chapter) => {
      const all = fixture.findings.filter((f) => f.theme === chapter.id);
      const findings = all
        .filter(hasDraft)
        .sort((a, b) => b.weight - a.weight || a.id.localeCompare(b.id));
      return { chapter, findings, weight: all.reduce((s, f) => s + f.weight, 0) };
    })
    .sort((a, b) => b.weight - a.weight || a.chapter.number - b.chapter.number)
    .map(({ chapter, findings }) => ({ chapter, findings }));
}

/** The text that goes into the draft: the evaluador's edit, else the agent's. */
export const draftText = (f: Finding, choice: DraftChoice | undefined): string =>
  choice?.text ?? f.icsara_draft ?? "";

/** The choice with `state`, keeping an edit; with no edit to keep, undecided means no entry. */
export function withState(
  choice: DraftChoice | undefined,
  state: DraftChoice["state"]
): DraftChoice | null {
  const text = choice?.text;
  if (text === undefined) return state === "pendiente" ? null : { state };
  return { state, text };
}

/** Saving an edit: trimmed; an empty edit falls back to the agent's draft. Never includes. */
export function saveEdit(choice: DraftChoice | undefined, edited: string): DraftChoice | null {
  const text = edited.trim();
  const state = choice?.state ?? "pendiente";
  if (text === "") return withState(undefined, state);
  return { state, text };
}

export function includedCount(chapters: DraftChapter[], choices: DraftChoices): number {
  return chapters.flatMap((c) => c.findings).filter((f) => choices[f.id]?.state === "incluida")
    .length;
}

/** "Cap. 1 · Descripción de proyecto\n1. …\n2. …", chapters separated by a blank line. */
export function draftClipboardText(chapters: DraftChapter[], choices: DraftChoices): string {
  return chapters
    .map(({ chapter, findings }) => {
      const lines = findings
        .filter((f) => choices[f.id]?.state === "incluida")
        .map((f, i) => `${String(i + 1)}. ${draftText(f, choices[f.id])}`);
      return lines.length === 0
        ? null
        : [`Cap. ${String(chapter.number)} · ${chapter.title}`, ...lines].join("\n");
    })
    .filter((block): block is string => block !== null)
    .join("\n\n");
}

function parseChoice(value: unknown): DraftChoice | null {
  if (typeof value !== "object" || value === null) return null;
  const v = value as Record<string, unknown>;
  if (v.state !== "incluida" && v.state !== "descartada" && v.state !== "pendiente") return null;
  return typeof v.text === "string" ? { state: v.state, text: v.text } : { state: v.state };
}

/** Parse stored choices; anything malformed is dropped. */
export function parseChoices(raw: string | null): DraftChoices {
  if (raw === null) return {};
  try {
    const parsed: unknown = JSON.parse(raw);
    if (typeof parsed !== "object" || parsed === null || Array.isArray(parsed)) return {};
    const out: DraftChoices = {};
    for (const [id, value] of Object.entries(parsed as Record<string, unknown>)) {
      const choice = parseChoice(value);
      if (choice !== null) out[id] = choice;
    }
    return out;
  } catch {
    return {};
  }
}

function readChoices(): DraftChoices {
  try {
    return parseChoices(window.localStorage.getItem(ICSARA_DRAFT_SLOT));
  } catch {
    return {};
  }
}

/** The evaluador's choices, kept in localStorage; null clears a finding's choice. */
export function useDraftChoices(): {
  choices: DraftChoices;
  choose: (id: string, choice: DraftChoice | null) => void;
} {
  const [choices, setChoices] = useState<DraftChoices>(readChoices);
  const choose = useCallback((id: string, choice: DraftChoice | null) => {
    setChoices((prev) => {
      const next: DraftChoices = Object.fromEntries(
        Object.entries(prev).filter(([key]) => key !== id)
      );
      if (choice !== null) next[id] = choice;
      try {
        window.localStorage.setItem(ICSARA_DRAFT_SLOT, JSON.stringify(next));
      } catch {
        // Storage blocked: keep the choices for this page only.
      }
      return next;
    });
  }, []);
  return { choices, choose };
}
