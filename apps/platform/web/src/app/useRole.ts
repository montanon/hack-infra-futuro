import { useMemo } from "react";

import { parseRole, roleFromGroups, type Role } from "./roles";

/**
 * The signed-in user's role, from the Cognito groups `GET /api/me` returns (`MeOut.groups`), or
 * null when signed out or in no role group. Development builds also take `?rol=<role>` from the
 * address, so a role's screens can be tried without a Cognito user; production builds ignore it.
 */
export function useRole(groups: readonly string[] | undefined): Role | null {
  return useMemo(() => {
    if (import.meta.env.DEV) {
      const override = parseRole(new URLSearchParams(window.location.search).get("rol"));
      if (override) return override;
    }
    return groups ? roleFromGroups(groups) : null;
  }, [groups]);
}
