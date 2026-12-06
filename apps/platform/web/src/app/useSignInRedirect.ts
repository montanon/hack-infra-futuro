import { useEffect } from "react";

import { type Groups, useSession } from "@/features/auth";

import { ROLE_HOME, SIGN_IN_SCREEN, type Role } from "./roles";
import type { Screen } from "./screens";
import { currentAddress, rememberReturn, returnScreen, takeReturn } from "./signInReturn";

interface Args {
  screens: readonly Screen[];
  visible: readonly Screen[];
  role: Role | null;
  groups: Groups;
  /** The groups came from the caller (tests), so the session need not be read. */
  given: boolean;
  /** The screen the address asks for. */
  requested: string | null;
  current: Screen | undefined;
  go: (id: string) => void;
}

/** A gated screen the address asks for, when the visitor is signed out: it waits for sign-in. */
export function gatedRequest(a: {
  screens: readonly Screen[];
  role: Role | null;
  /** The session is read and nobody is signed in. */
  signedOut: boolean;
  requested: string | null;
}) {
  if (!a.signedOut || a.role !== null || a.requested === null) return null;
  const gated = a.screens.some((s) => s.id === a.requested && s.roles !== undefined);
  return gated ? a.requested : null;
}

/** Where a signed-in role goes, and the address to restore with it (a resumed deep link). */
export function landing(
  role: Role,
  back: string | null,
  at: { currentId: string | undefined; requested: string | null },
  visible: readonly Screen[]
): { screen: string; address?: string } | null {
  const home = ROLE_HOME[role];
  if (back === null) return arrivedElsewhere(at, visible) ? { screen: home } : null;
  const screen = returnScreen(back);
  // A deep link this role cannot see (or none): the role's own home instead.
  if (screen === null || !visible.some((s) => s.id === screen)) return { screen: home };
  return { screen, address: back };
}

/** On the sign-in screen, or at a link to a screen this role cannot see (a notice link names the
 * screen the server guessed): the role's home takes over, and the link's other parameters stay. */
function arrivedElsewhere(
  at: { currentId: string | undefined; requested: string | null },
  visible: readonly Screen[]
): boolean {
  if (at.currentId === SIGN_IN_SCREEN) return true;
  return at.requested !== null && !visible.some((s) => s.id === at.requested);
}

/**
 * Sends a signed-out visitor who opens a gated screen to `ingresar`, keeping the screen, and takes
 * a user who has just signed in to that screen or to their role's home.
 */
export function useSignInRedirect(a: Args) {
  const { screens, visible, role, requested, go } = a;
  const currentId = a.current?.id;
  const session = useSession();
  const signedOut = (a.given || !session.isPending) && a.groups.status === "signedOut";
  useEffect(() => {
    const open = (id: string) => {
      go(visible.some((s) => s.id === id) ? id : (visible[0]?.id ?? id));
    };
    const waiting = gatedRequest({ screens, role, signedOut, requested });
    if (waiting !== null) {
      rememberReturn(currentAddress());
      open(SIGN_IN_SCREEN);
      return;
    }
    if (role === null) return;
    const target = landing(role, takeReturn(), { currentId, requested }, visible);
    if (target === null) return;
    // The deep link's own parameters (a case, a tab) come back with its screen.
    if (target.address !== undefined) window.history.replaceState(null, "", target.address);
    open(target.screen);
  }, [screens, visible, role, signedOut, requested, currentId, go]);
}
