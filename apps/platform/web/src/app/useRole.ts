import { useEffect, useSyncExternalStore } from "react";

import { useSession } from "@/features/auth";

import { parseRole, roleFromGroups, type Role } from "./roles";

/** Where this tab keeps the role picked in demo mode, so links need not carry `?rol=`. */
export const DEMO_ROLE_KEY = "hif.demo.rol";

const listeners = new Set<() => void>();

function notify() {
  for (const listener of listeners) listener();
}

function subscribe(listener: () => void) {
  listeners.add(listener);
  return () => {
    listeners.delete(listener);
  };
}

function keptRole(): Role | null {
  return parseRole(sessionStorage.getItem(DEMO_ROLE_KEY));
}

/** Enters demo mode as `role` for this tab. */
export function setDemoRole(role: Role): void {
  sessionStorage.setItem(DEMO_ROLE_KEY, role);
  notify();
}

/** Leaves demo mode: forgets the kept role and drops `?rol=` from the address. */
export function leaveDemo(): void {
  sessionStorage.removeItem(DEMO_ROLE_KEY);
  const address = new URL(window.location.href);
  if (address.searchParams.has("rol")) {
    address.searchParams.delete("rol");
    window.history.replaceState(window.history.state, "", address);
  }
  notify();
}

/**
 * Demo mode is on when the API signs everyone in as its dev user (`/api/auth/config` says
 * `dev`), whatever the build: a bundle served by Compose in dev auth has it, a deploy on
 * Cognito never does (ADR-0029).
 */
export function useDemoMode(): boolean {
  return useSession().data?.kind === "dev";
}

/** The role picked in demo mode, kept or in the address, or null outside demo mode. */
export function useDemoRole(): Role | null {
  const demo = useDemoMode();
  const kept = useSyncExternalStore(subscribe, keptRole);
  const asked = parseRole(new URLSearchParams(window.location.search).get("rol"));
  const role = demo ? (asked ?? kept) : null;
  useEffect(() => {
    // A `?rol=` link is kept too, so the role survives links that do not carry it.
    if (demo && asked !== null && asked !== kept) setDemoRole(asked);
  }, [demo, asked, kept]);
  return role;
}

/**
 * The signed-in user's role, from the Cognito groups `GET /api/me` returns (`MeOut.groups`), or
 * null when signed out or in no role group. In demo mode the picked role (`?rol=` or the one kept
 * for the tab) comes first, so a role's screens can be tried without a Cognito user.
 */
export function useRole(groups: readonly string[] | undefined): Role | null {
  const demoRole = useDemoRole();
  if (demoRole !== null) return demoRole;
  return groups ? roleFromGroups(groups) : null;
}
