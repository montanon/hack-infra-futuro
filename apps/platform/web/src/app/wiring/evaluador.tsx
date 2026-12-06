// The evaluador's screens: the feature composed with what other features own (the follow button).
import { lazy } from "react";

import type { Screen } from "../screens";

export const EVALUADOR_SCREENS: Screen[] = [
  {
    id: "evaluador",
    label: "Casos",
    roles: ["evaluador"],
    view: lazy(async () => {
      const [{ EvaluadorScreen }, { FollowButton }] = await Promise.all([
        import("@/features/evaluador"),
        import("@/features/notifications"),
      ]);
      return {
        default: () => <EvaluadorScreen caseActions={(id) => <FollowButton caseId={id} />} />,
      };
    }),
  },
  {
    id: "vista-actores",
    label: "Vista por actor",
    roles: ["evaluador"],
    view: lazy(() =>
      import("@/features/evaluador").then((m) => ({ default: m.VistaActoresScreen }))
    ),
  },
];
