import { useEffect } from "react";

import { type Groups, useSession } from "@/features/auth";

import { ROLE_HOME, SIGN_IN_SCREEN, type Role } from "./roles";
import type { Screen } from "./screens";
import { rememberReturn, takeReturn } from "./signInReturn";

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

/** Where a signed-in role goes: the deep link kept before sign-in, else home from `ingresar`. */
export function landing(role: Role, back: string | null, currentId: string | undefined) {
  if (back !== null) return back === "" ? ROLE_HOME[role] : back;
  return currentId === SIGN_IN_SCREEN ? ROLE_HOME[role] : null;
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
      rememberReturn(waiting);
      open(SIGN_IN_SCREEN);
      return;
    }
    if (role === null) return;
    const target = landing(role, takeReturn(), currentId);
    if (target !== null) open(target);
  }, [screens, visible, role, signedOut, requested, currentId, go]);
}
