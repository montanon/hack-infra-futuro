// The titular's one-click answers to the agent's findings ("Revisado" / "Descartar"), kept in
// localStorage so the evaluador's tab sees them too (the `storage` event). No backend: HIF-246
// replays a committed fixture, and a disposition is the titular's own unverified declaration.
import { useCallback, useSyncExternalStore } from "react";

import type { PrecedentsFixture } from "./types";

export type Disposition = "revisado" | "descartado";

export const DISPOSITIONS_SLOT = "hif.precedentes.dispositions.v1";

const EMPTY: Record<string, Disposition> = {};

const isDisposition = (value: unknown): value is Disposition =>
  value === "revisado" || value === "descartado";

/** Parse a stored value, keeping only well-formed entries; anything else reads as empty. */
export function parseDispositions(raw: string | null): Record<string, Disposition> {
  if (raw === null) return EMPTY;
  try {
    const parsed: unknown = JSON.parse(raw);
    if (typeof parsed !== "object" || parsed === null || Array.isArray(parsed)) return EMPTY;
    const out: Record<string, Disposition> = {};
    for (const [id, value] of Object.entries(parsed)) {
      if (isDisposition(value)) out[id] = value;
    }
    return out;
  } catch {
    return EMPTY;
  }
}

function readRaw(): string | null {
  try {
    return window.localStorage.getItem(DISPOSITIONS_SLOT);
  } catch {
    return null;
  }
}

// One cached snapshot per stored string, so useSyncExternalStore sees a stable object.
let cache: { raw: string | null; value: Record<string, Disposition> } = { raw: null, value: EMPTY };

function getSnapshot(): Record<string, Disposition> {
  const raw = readRaw();
  if (raw !== cache.raw) cache = { raw, value: parseDispositions(raw) };
  return cache.value;
}

const getServerSnapshot = () => EMPTY;

// Same-tab listeners: several hooks on one page (outline, verdict button) stay in step.
const listeners = new Set<() => void>();

function subscribe(listener: () => void): () => void {
  listeners.add(listener);
  const onStorage = (event: StorageEvent) => {
    if (event.key === null || event.key === DISPOSITIONS_SLOT) listener();
  };
  window.addEventListener("storage", onStorage);
  return () => {
    listeners.delete(listener);
    window.removeEventListener("storage", onStorage);
  };
}

/** Set or clear (null) one finding's disposition and tell every subscriber in this tab. */
export function writeDisposition(findingId: string, d: Disposition | null): void {
  const rest = Object.entries(getSnapshot()).filter(([id]) => id !== findingId);
  const next: Record<string, Disposition> = Object.fromEntries(
    d === null ? rest : [...rest, [findingId, d]]
  );
  try {
    window.localStorage.setItem(DISPOSITIONS_SLOT, JSON.stringify(next));
  } catch {
    // Storage full or blocked: the choice is lost on reload, the screen still works.
    cache = { raw: cache.raw, value: next };
  }
  for (const listener of listeners) listener();
}

export function useDispositions(): {
  dispositions: Record<string, Disposition>;
  dispose: (findingId: string, d: Disposition | null) => void;
} {
  const dispositions = useSyncExternalStore(subscribe, getSnapshot, getServerSnapshot);
  const dispose = useCallback((findingId: string, d: Disposition | null) => {
    writeDisposition(findingId, d);
  }, []);
  return { dispositions, dispose };
}

/** Every finding the agent did not find in the DIA has a disposition from the titular. */
export function readyToFile(fixture: PrecedentsFixture, d: Record<string, Disposition>): boolean {
  return fixture.findings
    .filter((finding) => finding.status === "no_encontrado")
    .every((finding) => d[finding.id] !== undefined);
}
