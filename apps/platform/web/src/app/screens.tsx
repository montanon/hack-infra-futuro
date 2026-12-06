// The screen list: one entry per screen, in the order of the top bar (HIF-84).
// To add a screen: `npm run new:feature <name>`, then add one entry here.
import { lazy, type ReactNode } from "react";

export interface Screen {
  /** Its address: `?screen=<id>`. Lowercase, no spaces. */
  id: string;
  /** Its name in the top bar. */
  label: string;
  /** Fills the area edge to edge (a map) instead of sitting in the page column. */
  bleed?: boolean;
  render: () => ReactNode;
}

// Each screen loads on first visit, so the map's libraries never slow down the others.
const MapScreen = lazy(() => import("@/features/map").then((m) => ({ default: m.MapScreen })));
const GalleryScreen = lazy(() =>
  import("@/features/gallery").then((m) => ({ default: m.GalleryScreen }))
);

export const SCREENS: Screen[] = [
  { id: "mapa", label: "Mapa", bleed: true, render: () => <MapScreen /> },
  // The component kit, to build screens from (development builds only).
  ...(import.meta.env.DEV
    ? [{ id: "galeria", label: "Galería", render: () => <GalleryScreen /> }]
    : []),
];
