import { useCallback, useEffect, useState } from "react";

import type { Screen } from "./screens";

function addressId(): string | null {
  return new URLSearchParams(window.location.search).get("screen");
}

/**
 * The screen on show, kept in the address (`?screen=<id>`): a reload or a shared link opens the
 * same screen, and the browser's Back and Forward move between screens. No router needed.
 *
 * The requested id is kept, not the screen: the list can change after the first render (a role
 * arrives from `/api/me`, or is lost), and the screen is looked up in the list each time, falling
 * back to `home` (a role's home), or else the first, while the requested one is not in it.
 */
export function useScreen(screens: Screen[], home?: string) {
  const [requested, setRequested] = useState(addressId);

  useEffect(() => {
    const onPop = () => {
      setRequested(addressId());
    };
    window.addEventListener("popstate", onPop);
    return () => {
      window.removeEventListener("popstate", onPop);
    };
  }, []);

  const current =
    screens.find((s) => s.id === requested) ?? screens.find((s) => s.id === home) ?? screens[0];

  const go = useCallback(
    (id: string) => {
      const next = screens.find((s) => s.id === id);
      if (!next || next === current) return;
      // Only `screen` changes: a feature's own parameters and the hash stay in the address.
      const address = new URL(window.location.href);
      address.searchParams.set("screen", id);
      window.history.pushState(null, "", address);
      setRequested(id);
    },
    [screens, current]
  );

  return { current, go, requested };
}
