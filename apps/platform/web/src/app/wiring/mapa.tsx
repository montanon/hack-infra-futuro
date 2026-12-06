// The map, composed with the way from a project to its case: the map feature knows no roles, so
// app/ turns "Ver el proyecto" into the signed-in role's case page, or into ingresar.
import { useGroups } from "@/features/auth";
import { findProjectCase, MapScreen } from "@/features/map";

import { useRole } from "../useRole";
import { projectOpener } from "./projectOpener";

export function MapaScreen() {
  const groups = useGroups();
  const role = useRole(groups.status === "known" ? groups.groups : undefined);
  return (
    <MapScreen
      onOpenProject={projectOpener(role, findProjectCase)}
      signedIn={groups.status !== "signedOut"}
    />
  );
}
