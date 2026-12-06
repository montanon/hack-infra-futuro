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

  // The list can shrink while a screen is open (a role change hides it): fall back to the address.
  const shown = current !== undefined && screens.includes(current) ? current : fromAddress(screens);

  const go = useCallback(
    (id: string) => {
      const next = screens.find((s) => s.id === id);
      if (!next || next === shown) return;
      // Only `screen` changes: a feature's own parameters and the hash stay in the address.
      const address = new URL(window.location.href);
      address.searchParams.set("screen", id);
      window.history.pushState(null, "", address);
      setCurrent(next);
    },
    [screens, shown]
  );

  return { current: shown, go };
}
