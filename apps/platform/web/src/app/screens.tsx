// The screen list: one entry per screen, in the order of the top bar (HIF-84).
// To add a screen: `npm run new:feature <name>`, then add one entry here.
import { lazy, type ComponentType } from "react";

import type { Role } from "./roles";

export interface Screen {
  /** Its address: `?screen=<id>`. Lowercase, no spaces. */
  id: string;
  /** Its name in the top bar. */
  label: string;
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
    id: "ciudadanos",
    label: "Ciudadanos",
    view: lazy(() =>
      import("@/features/observations").then((m) => ({ default: m.ObservationsScreen }))
    ),
  },
  {
    id: "titulares",
    label: "Titulares de proyectos",
    view: lazy(() =>
      import("@/features/proponents").then((m) => ({ default: m.ProponentsScreen }))
    ),
  },
  {
    id: "mapa",
    label: "Mapa de proyectos",
    bleed: true,
    view: lazy(() => import("@/features/map").then((m) => ({ default: m.MapScreen }))),
  },
  // No similares screen: the report lives inside the map view (HIF-46).
  {
    id: "evaluador",
    label: "Evaluación",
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
    label: "Vecino",
    roles: ["vecino"],
    view: lazy(() => import("@/features/vecino").then((m) => ({ default: m.VecinoScreen }))),
  },
  {
    id: "titular",
    label: "Titular",
    roles: ["titular"],
    view: lazy(() => import("@/features/titular").then((m) => ({ default: m.TitularScreen }))),
  },
  {
    id: "ingresar",
    label: "Ingresar",
    view: lazy(() => import("./Ingresar").then((m) => ({ default: m.Ingresar }))),
  },
  // The component kit, to build screens from (development builds only).
  ...(import.meta.env.DEV
    ? [
        {
          id: "galeria",
          label: "Galería",
          view: lazy(() =>
            import("@/features/gallery").then((m) => ({ default: m.GalleryScreen }))
          ),
        },
      ]
    : []),
];
