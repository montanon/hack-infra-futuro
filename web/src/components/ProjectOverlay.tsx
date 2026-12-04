import { useEffect, useMemo, useRef, useState } from "react";

import { MapLibreOverlay } from "@deck.gl/maplibre";
import type { Map as MaplibreMap } from "maplibre-gl";

import { createProjectLayers } from "@/map/projectLayers";
import type { LayerMode, ProjectSelection } from "@/map/projectLayers";
import { generateProjects } from "@/map/seed";

interface Props {
  map: MaplibreMap;
  onSelect: (selection: ProjectSelection) => void;
}

/**
 * Attaches a deck.gl overlay (overlaid mode — the deck canvas sits on top of the map)
 * to a maplibre map and owns the layer-mode toggle and the year filter. Emits picks
 * upward; it does not render project details itself.
 */
export function ProjectOverlay({ map, onSelect }: Props) {
  const overlayRef = useRef<MapLibreOverlay | null>(null);
  const [mode, setMode] = useState<LayerMode>("points");

  const projects = useMemo(() => generateProjects(), []);
  const yearMin = useMemo(() => Math.min(...projects.map((p) => p.year)), [projects]);
  const yearMax = useMemo(() => Math.max(...projects.map((p) => p.year)), [projects]);
  const [year, setYear] = useState(yearMax);

  const visible = useMemo(() => projects.filter((p) => p.year <= year), [projects, year]);

  useEffect(() => {
    const control = new MapLibreOverlay({ layers: [] });
    map.addControl(control);
    overlayRef.current = control;
    return () => {
      overlayRef.current = null;
      map.removeControl(control);
    };
  }, [map]);

  // Declared after the attach effect so `overlayRef` is always current: on mount and on
  // a `map` change the control exists by the time this runs.
  useEffect(() => {
    overlayRef.current?.setProps({
      layers: createProjectLayers(visible, mode, { onSelect }),
    });
  }, [map, visible, mode, onSelect]);

  return (
    <div className="project-overlay-controls">
      <div className="toggle-group" role="group" aria-label="Vista del mapa">
        <button
          type="button"
          aria-pressed={mode === "points"}
          onClick={() => {
            setMode("points");
          }}
        >
          Puntos
        </button>
        <button
          type="button"
          aria-pressed={mode === "density"}
          onClick={() => {
            setMode("density");
          }}
        >
          Densidad
        </button>
      </div>
      <label className="year-filter">
        Ingreso hasta {year}
        <input
          type="range"
          min={yearMin}
          max={yearMax}
          step={1}
          value={year}
          onChange={(event) => {
            setYear(Number(event.target.value));
          }}
        />
      </label>
      <span className="project-count">{visible.length} proyectos</span>
      <span className="hint">Haz clic en un punto o hexágono</span>
    </div>
  );
}
