// The simulated filing from "Nuevo ingreso" (HIF-246), kept in localStorage so the evaluador's
// tab sees it (the `storage` event), as dispositions.ts does. Nothing is sent anywhere: the demo
// never files in e-SEIA. The titular's statuses and answers are their own, unverified.
import { useCallback, useSyncExternalStore } from "react";

import { parseDispositions, type Disposition } from "./dispositions";
import type { ThemeId } from "./types";

export const SUBMISSION_SLOT = "hif.precedentes.submission.v1";

/** A chapter's state when filed: the agent's verdict, the titular's answer, or no verdict. */
export type ChapterSummary = "ok" | "parcial" | "observado" | "respondido" | "editado" | "vacio";

export interface Submission {
  submitted_at: string;
  project: { nombre: string; instrumento: string; tipologia: string; comuna: string };
  chapters: Partial<Record<ThemeId, ChapterSummary>>;
  dispositions: Record<string, Disposition>;
}

const SUMMARIES: readonly string[] = [
  "ok",
  "parcial",
  "observado",
  "respondido",
  "editado",
  "vacio",
];

const isRecord = (v: unknown): v is Record<string, unknown> =>
  typeof v === "object" && v !== null && !Array.isArray(v);

const str = (v: unknown): string => (typeof v === "string" ? v : "");

function parseChapters(raw: Record<string, unknown>): Partial<Record<ThemeId, ChapterSummary>> {
  const chapters: Partial<Record<ThemeId, ChapterSummary>> = {};
  for (const [id, value] of Object.entries(raw)) {
    if (typeof value === "string" && SUMMARIES.includes(value)) {
      chapters[id as ThemeId] = value as ChapterSummary;
    }
  }
  return chapters;
}

/** Parse a stored submission; anything malformed reads as none. */
export function parseSubmission(raw: string | null): Submission | null {
  if (raw === null) return null;
  try {
    const parsed: unknown = JSON.parse(raw);
    if (!isRecord(parsed) || typeof parsed.submitted_at !== "string") return null;
    if (!isRecord(parsed.project) || !isRecord(parsed.chapters)) return null;
    const p = parsed.project;
    return {
      submitted_at: parsed.submitted_at,
      project: {
        nombre: str(p.nombre),
        instrumento: str(p.instrumento),
        tipologia: str(p.tipologia),
        comuna: str(p.comuna),
      },
      chapters: parseChapters(parsed.chapters),
      dispositions: parseDispositions(JSON.stringify(parsed.dispositions ?? {})),
    };
  } catch {
    return null;
  }
}

function readRaw(): string | null {
  try {
    return window.localStorage.getItem(SUBMISSION_SLOT);
  } catch {
    return null;
  }
}

let cache: { raw: string | null; value: Submission | null } = { raw: null, value: null };

function getSnapshot(): Submission | null {
  const raw = readRaw();
  if (raw !== cache.raw) cache = { raw, value: parseSubmission(raw) };
  return cache.value;
}

const getServerSnapshot = () => null;

const listeners = new Set<() => void>();

function subscribe(listener: () => void): () => void {
  listeners.add(listener);
  const onStorage = (event: StorageEvent) => {
    if (event.key === null || event.key === SUBMISSION_SLOT) listener();
  };
  window.addEventListener("storage", onStorage);
  return () => {
    listeners.delete(listener);
    window.removeEventListener("storage", onStorage);
  };
}

/** Store (or clear, with null) the submission and tell every subscriber in this tab. */
export function writeSubmission(submission: Submission | null): void {
  try {
    if (submission === null) window.localStorage.removeItem(SUBMISSION_SLOT);
    else window.localStorage.setItem(SUBMISSION_SLOT, JSON.stringify(submission));
  } catch {
    // Storage blocked: keep it for this page only.
    cache = { raw: cache.raw, value: submission };
  }
  for (const listener of listeners) listener();
}

export function useSubmission(): {
  submission: Submission | null;
  submit: (s: Submission) => void;
  clear: () => void;
} {
  const submission = useSyncExternalStore(subscribe, getSnapshot, getServerSnapshot);
  const submit = useCallback((s: Submission) => {
    writeSubmission(s);
  }, []);
  const clear = useCallback(() => {
    writeSubmission(null);
  }, []);
  return { submission, submit, clear };
}
