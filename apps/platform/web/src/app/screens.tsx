// The screen list: one entry per screen, in the order of the top bar (HIF-84).
// To add a screen: `npm run new:feature <name>`, then add one entry here.
import { lazy, type ComponentType } from "react";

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
    id: "proyectos",
    label: "Proyectos",
    view: lazy(() => import("@/features/proyectos").then((m) => ({ default: m.ProyectosScreen }))),
  },
  {
    id: "evaluador",
    label: "Evaluación",
    view: lazy(() => import("@/features/evaluador").then((m) => ({ default: m.EvaluadorScreen }))),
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
