// The three signed-in roles (HIF-138), each read from a Cognito group of the same name and acting
// in the SEIA kernel as one actor.
import type { CaseEventRequest } from "@/api/client";

export type Role = "vecino" | "evaluador" | "titular";
export type Actor = CaseEventRequest["actor"];

/** In priority order: a user in several groups gets the first that matches. */
export const ROLES: readonly Role[] = ["evaluador", "titular", "vecino"];

/** The kernel actor each role fires events as (`?actor=` on the case endpoints). */
export const ROLE_ACTOR: Record<Role, Actor> = {
  vecino: "citizen",
  evaluador: "sea",
  titular: "titular",
};

/** The screen each role lands on after sign-in. */
export const ROLE_HOME: Record<Role, string> = {
  vecino: "vecino",
  evaluador: "evaluador",
  titular: "titular",
};

/** Where a notice's older case link opens for this reader: their role's home, a vecino's without a role. */
export function noticeHome(role: Role | null): string {
  return ROLE_HOME[role ?? "vecino"];
}

/** The screen a signed-out visitor is sent to, and where they sign in. */
export const SIGN_IN_SCREEN = "ingresar";

function isRole(value: string): value is Role {
  return (ROLES as readonly string[]).includes(value);
}

/** The role a user's Cognito groups give, or null when none names a role. Case-insensitive. */
export function roleFromGroups(groups: readonly string[]): Role | null {
  const names = new Set(groups.map((g) => g.trim().toLowerCase()));
  return ROLES.find((r) => names.has(r)) ?? null;
}

/** Parses a role name, as the development override takes it from the address. */
export function parseRole(value: string | null): Role | null {
  const name = value?.trim().toLowerCase() ?? "";
  return isRole(name) ? name : null;
}
