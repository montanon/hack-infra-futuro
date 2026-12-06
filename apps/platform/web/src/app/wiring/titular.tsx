// The titular's screens.
import { lazy } from "react";

import type { Screen } from "../screens";

export const TITULAR_SCREENS: Screen[] = [
  {
    id: "titular",
    label: "Mis proyectos",
    roles: ["titular"],
    view: lazy(() => import("@/features/titular").then((m) => ({ default: m.TitularScreen }))),
  },
];
