import type { Groups, Session } from "@/features/auth";
import type { SignInStatus } from "@/features/landing";

import type { Role } from "./roles";

/** Where the visitor stands, from the session (features/auth) and the role (app). */
export function signInStatus(session: Session, groups: Groups, role: Role | null): SignInStatus {
  if (role !== null) return { kind: "signedIn" };
  switch (session.kind) {
    case "disabled":
      return { kind: "disabled" };
    case "signedOut":
      return { kind: "signedOut" };
    case "signInFailed":
      return { kind: "failed", message: session.message };
    case "dev":
    case "signedIn":
      if (groups.status === "failed") return { kind: "unavailable" };
      return groups.status === "known" ? { kind: "noRole" } : { kind: "loading" };
  }
}
