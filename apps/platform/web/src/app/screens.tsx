// The screen list: one entry per screen, in the order of the top bar (HIF-84). The bar is the public
// site's (ungated screens) or a role's application (its gated screens): see shellNav.ts.
// To add a screen: `npm run new:feature <name>`, then add one entry here.
import { lazy, type ComponentType } from "react";

import type { Role } from "./roles";

export interface Screen {
  /** Its address: `?screen=<id>`. Lowercase, no spaces. */
  id: string;
  /** Its name in the top bar. */
  label: string;
  /**
   * An ungated screen sits in the public site's bar. "both": the application's bar lists it too,
   * after the role's screens, and frames it for a viewer with a role (the map). "none": no bar lists
   * it; it is reached by address (ingresar, galeria).
   */
  bar?: "both" | "none";
  /** Fills the area edge to edge (a map) instead of sitting in the page column. */
  bleed?: boolean;
  /**
   * The screen itself. Wrap it in lazy() so it loads on first visit: the map's libraries then
   * never slow down the other screens.
   */
  view: ComponentType;
  /**
   * The roles that see it. Leave it out for a screen everyone sees, signed in or not; with it, only
   * a signed-in user of one of these roles finds it in the top bar or can open it by address.
   */
  roles?: readonly Role[];
}

/** The screens a user of `role` sees (null: signed out or in no role group), in their order. */
export function visibleScreens(screens: readonly Screen[], role: Role | null): Screen[] {
  return screens.filter((s) => s.roles === undefined || (role !== null && s.roles.includes(role)));
}

export const SCREENS: Screen[] = [
  {
    id: "inicio",
    label: "Inicio",
    view: lazy(() => import("@/features/landing").then((m) => ({ default: m.LandingScreen }))),
  },
  {
    id: "mapa",
    label: "Mapa",
    bar: "both",
    bleed: true,
    view: lazy(() => import("@/features/map").then((m) => ({ default: m.MapScreen }))),
  },
  // No similares screen: the report lives inside the map view (HIF-46).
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
  {
    id: "titular",
    label: "Mis proyectos",
    roles: ["titular"],
    view: lazy(() => import("@/features/titular").then((m) => ({ default: m.TitularScreen }))),
  },
  {
    id: "ingresar",
    label: "Ingresar",
    bar: "none",
    view: lazy(() => import("./Ingresar").then((m) => ({ default: m.Ingresar }))),
  },
  // The component kit, to build screens from (development builds only).
  ...(import.meta.env.DEV
    ? [
        {
          id: "galeria",
          label: "Galería",
          bar: "none" as const,
          view: lazy(() =>
            import("@/features/gallery").then((m) => ({ default: m.GalleryScreen }))
          ),
        },
      ]
    : []),
];
