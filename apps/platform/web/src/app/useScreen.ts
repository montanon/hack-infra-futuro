import { useCallback, useEffect, useState } from "react";

import type { Screen } from "./screens";

function fromAddress(screens: Screen[]): Screen | undefined {
  const id = new URLSearchParams(window.location.search).get("screen");
  return screens.find((s) => s.id === id) ?? screens[0];
}

/**
 * The screen on show, kept in the address (`?screen=<id>`): a reload or a shared link opens the
 * same screen, and the browser's Back and Forward move between screens. No router needed.
 */
export function useScreen(screens: Screen[]) {
  const [current, setCurrent] = useState(() => fromAddress(screens));

  useEffect(() => {
    const onPop = () => {
      setCurrent(fromAddress(screens));
    };
    window.addEventListener("popstate", onPop);
    return () => {
      window.removeEventListener("popstate", onPop);
    };
  }, [screens]);

  const go = useCallback(
    (id: string) => {
      const next = screens.find((s) => s.id === id);
      if (!next) return;
      window.history.pushState(null, "", `?screen=${encodeURIComponent(id)}`);
      setCurrent(next);
    },
    [screens]
  );

  return { current, go };
}
