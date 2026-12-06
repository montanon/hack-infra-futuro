import { type QueryClient, useQueryClient } from "@hif/web/query";
import { useEffect, useRef } from "react";

import type { Screen } from "./screens";

/** How long to wait where the browser has no idle callback (Safari): the opened screen comes first. */
export const WARM_FALLBACK_MS = 2000;
/** The longest the warm-up waits for an idle moment on a page that never quiets down. */
const IDLE_TIMEOUT_MS = 5000;

interface Link {
  saveData?: boolean;
  effectiveType?: string;
}

/** The visitor asked to save data, or the link is too slow to spend on a screen not yet opened. */
function sparesData(): boolean {
  const link = (navigator as Navigator & { connection?: Link }).connection;
  return link?.saveData === true || (link?.effectiveType ?? "").endsWith("2g");
}

function whenIdle(run: () => void): () => void {
  if (typeof requestIdleCallback === "function") {
    const id = requestIdleCallback(run, { timeout: IDLE_TIMEOUT_MS });
    return () => {
      cancelIdleCallback(id);
    };
  }
  const id = setTimeout(run, WARM_FALLBACK_MS);
  return () => {
    clearTimeout(id);
  };
}

/**
 * Once the opened screen is up and the browser is idle, start the chunks and data of the other screens
 * the visitor can open, so a click on the bar shows the screen instead of waiting on the network
 * (HIF-247: the map's ~540 KB of maplibre and deck.gl and its projects). Each screen is warmed once.
 */
export function useWarmScreens(visible: Screen[], current: Screen | undefined): void {
  const client: QueryClient = useQueryClient();
  const warmed = useRef(new Set<string>());
  useEffect(() => {
    // App already started the opened screen's data: it needs no warming, now or after a move.
    if (current?.prefetch !== undefined) warmed.current.add(current.id);
    if (sparesData()) return undefined;
    const cold = visible.filter((s) => s.prefetch !== undefined && !warmed.current.has(s.id));
    if (cold.length === 0) return undefined;
    return whenIdle(() => {
      if (sparesData()) return;
      for (const s of cold) {
        warmed.current.add(s.id);
        // A warm-up is a bonus: a failure here never surfaces; the screen reports its own on open.
        void Promise.resolve()
          .then(() => s.prefetch?.(client))
          .catch(() => undefined);
      }
    });
  }, [visible, current, client]);
}
