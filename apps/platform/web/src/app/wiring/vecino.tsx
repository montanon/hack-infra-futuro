// The vecino's screens: the feature composed with what other features own (the follow button).
import { lazy } from "react";

import type { Screen } from "../screens";

export const VECINO_SCREENS: Screen[] = [
  {
    id: "vecino",
    label: "Mis proyectos",
    roles: ["vecino"],
    view: lazy(async () => {
      const [{ VecinoScreen }, { FollowButton }] = await Promise.all([
        import("@/features/vecino"),
        import("@/features/notifications"),
      ]);
      return {
        default: () => (
          <VecinoScreen
            caseActions={(id) => <FollowButton caseId={id} label="Seguir este proyecto" />}
          />
        ),
      };
    }),
  },
];
