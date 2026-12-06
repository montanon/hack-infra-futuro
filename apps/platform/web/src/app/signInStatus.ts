import type { Groups, Session } from "@/features/auth";
import type { SignInStatus } from "@/features/landing";

import type { Role } from "./roles";

/** Where the visitor stands, from the session (features/auth) and the role (app). */
export function signInStatus(session: Session, groups: Groups, role: Role | null): SignInStatus {
  if (role !== null) return { kind: "signedIn", email: emailOf(session) };
  switch (session.kind) {
    case "disabled":
      return { kind: "disabled" };
    case "signedOut":
      return { kind: "signedOut" };
    case "signInFailed":
      return { kind: "failed", message: session.message };
    case "dev":
      // Dev sign-in has no Cognito groups: the presenter picks a role in the demo card.
      return withGroups(groups, { kind: "pickRole" });
    case "signedIn":
      return withGroups(groups, { kind: "noRole" });
  }
}

/** A signed-in session's status while `/api/me` answers; `none` once it says: no role group. */
function withGroups(groups: Groups, none: SignInStatus): SignInStatus {
  if (groups.status === "failed") return { kind: "unavailable" };
  return groups.status === "known" ? none : { kind: "loading" };
}

/** Who to greet: the signed-in or dev user's email; empty where the session names nobody. */
function emailOf(session: Session): string {
  return session.kind === "signedIn" || session.kind === "dev" ? session.email : "";
}
