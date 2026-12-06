import "maplibre-gl/dist/maplibre-gl.css";

import * as maplibregl from "maplibre-gl";
import workerUrl from "maplibre-gl/dist/maplibre-gl-worker.mjs?url";
import { Notice } from "@hif/web/ui";
import { useEffect, useRef, useState } from "react";

import { tokenColour } from "./colour";

import type { NearbyProject, Point } from "./data";

import "./proyectos.css";

// The keyless basemap the 3D map already uses (OpenFreeMap), in its plain 2D style.
const STYLE_URL = "https://tiles.openfreemap.org/styles/positron";
const SOURCE = "proyectos";
const START_ZOOM = 9;

interface Props {
  start: Point;
  projects: NearbyProject[];
  onSelect: (id: number) => void;
  /** The map's centre after the person pans or zooms it. */
  onMove: (centre: Point) => void;
}

type Collection = GeoJSON.FeatureCollection<GeoJSON.Point, { id: number }>;

function collection(projects: NearbyProject[]): Collection {
  return {
    type: "FeatureCollection",
    features: projects.map((p) => ({
      type: "Feature",
      geometry: { type: "Point", coordinates: [p.lon, p.lat] },
      properties: { id: p.id },
    })),
  };
}

/** Paints the dots from the kit's tokens, resolved for the current theme. */
function paintDots(map: maplibregl.Map) {
  if (map.getLayer(SOURCE) === undefined) return;
  map.setPaintProperty(SOURCE, "circle-color", tokenColour("--color-brand"));
  map.setPaintProperty(SOURCE, "circle-stroke-color", tokenColour("--color-surface"));
}

/** A plain 2D map with one dot per project; a click on a dot selects it. */
export function ProjectMap({ start, projects, onSelect, onMove }: Props) {
  const container = useRef<HTMLDivElement>(null);
  const map = useRef<maplibregl.Map | null>(null);
  const [failed, setFailed] = useState(false);
  // Read when the style loads and on every change, without rebuilding the map.
  const latest = useRef({ projects, onSelect, onMove });
  // Only where the map opens: a later start never rebuilds it and loses the person's view.
  const opening = useRef(start);
  useEffect(() => {
    latest.current = { projects, onSelect, onMove };
  });

  useEffect(() => {
    if (container.current === null) return;
    // maplibre resolves its worker next to import.meta.url, which Vite's pre-bundling breaks.
    maplibregl.setWorkerUrl(workerUrl);
    const built = new maplibregl.Map({
      container: container.current,
      style: STYLE_URL,
      center: [opening.current.lon, opening.current.lat],
      zoom: START_ZOOM,
    });
    built.addControl(new maplibregl.NavigationControl({ showCompass: false }));
    built.on("load", () => {
      built.addSource(SOURCE, { type: "geojson", data: collection(latest.current.projects) });
      built.addLayer({
        id: SOURCE,
        type: "circle",
        source: SOURCE,
        // Paint takes numbers in pixels, not CSS: no size token can reach it.
        paint: { "circle-radius": 6, "circle-stroke-width": 1 },
      });
      paintDots(built);
    });
    // The basemap is an outside service: if its style never loads, say so instead of a blank box.
    built.on("error", () => {
      if (!built.isStyleLoaded()) setFailed(true);
    });
    // The theme lives on <html data-theme> and, for "system", in the OS setting.
    const theme = new MutationObserver(() => {
      paintDots(built);
    });
    theme.observe(document.documentElement, { attributes: true, attributeFilter: ["data-theme"] });
    const scheme = window.matchMedia("(prefers-color-scheme: dark)");
    const repaint = () => {
      paintDots(built);
    };
    scheme.addEventListener("change", repaint);
    built.on("click", SOURCE, (event) => {
      const id: unknown = event.features?.[0]?.properties.id;
      if (typeof id === "number") latest.current.onSelect(id);
    });
    built.on("mouseenter", SOURCE, () => {
      built.getCanvas().style.cursor = "pointer";
    });
    built.on("mouseleave", SOURCE, () => {
      built.getCanvas().style.cursor = "";
    });
    built.on("moveend", () => {
      const centre = built.getCenter();
      latest.current.onMove({ lon: centre.lng, lat: centre.lat });
    });
    map.current = built;
    return () => {
      theme.disconnect();
      scheme.removeEventListener("change", repaint);
      built.remove();
      map.current = null;
    };
  }, []);

  useEffect(() => {
    const source = map.current?.getSource<maplibregl.GeoJSONSource>(SOURCE);
    if (source !== undefined) void source.setData(collection(projects));
  }, [projects]);

  return (
    <>
      {failed && (
        <Notice tone="warning" title="El mapa no se pudo cargar">
          La lista de proyectos sigue disponible abajo.
        </Notice>
      )}
      <div ref={container} className="proyectos-map" role="region" aria-label="Mapa de proyectos" />
    </>
  );
}
