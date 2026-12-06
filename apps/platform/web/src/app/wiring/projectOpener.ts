// Where "Ver el proyecto" on the map leads: the signed-in role's case page, or ingresar.
import type { OpenProject } from "@/features/map";

import { ROLE_HOME, type Role, SIGN_IN_SCREEN } from "../roles";

/** Moves to `?screen=<screen>` (and `&caso=<id>`) as a new history entry; screens listen for popstate. */
function go(screen: string, caseId?: number) {
  const address = new URL(window.location.href);
  address.searchParams.set("screen", screen);
  if (caseId === undefined) address.searchParams.delete("caso");
  else address.searchParams.set("caso", String(caseId));
  window.history.pushState(null, "", address);
  window.dispatchEvent(new PopStateEvent("popstate"));
}

/**
 * Opens a project's real expediente case on `role`'s case page; signed out, the visitor is sent
 * to sign in. Resolves to false, without moving, when the project has no case.
 */
export function projectOpener(
  role: Role | null,
  findCase: (seiaId: number) => Promise<number | null>
): OpenProject {
  return async (seiaId) => {
    if (role === null) {
      go(SIGN_IN_SCREEN);
      return true;
    }
    const caseId = await findCase(seiaId);
    if (caseId === null) return false;
    go(ROLE_HOME[role], caseId);
    return true;
  };
}
