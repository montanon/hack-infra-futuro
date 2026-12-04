import { useEffect, useMemo, useRef, useState } from "react";

import { MapLibreOverlay } from "@deck.gl/maplibre";
import type { Map as MaplibreMap } from "maplibre-gl";

import { createProjectLayers } from "@/map/projectLayers";
import type { LayerMode, ProjectSelection } from "@/map/projectLayers";
import type { Project } from "@/map/seed";
import { loadProjects, type ProjectDataset } from "@/map/projectSource";

const EMPTY_PROJECTS: Project[] = [];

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

  // The real capture is a static file, so this is one fetch that cannot fail the page: on any
  // trouble `loadProjects` hands back generated projects, labelled as such.
  const [dataset, setDataset] = useState<ProjectDataset | null>(null);
  useEffect(() => {
    let alive = true;
    void loadProjects().then((loaded) => {
      if (alive) setDataset(loaded);
    });
    return () => {
      alive = false;
    };
  }, []);

  const projects = dataset?.projects ?? EMPTY_PROJECTS;
  // `Math.min(...projects)` would spread 28,605 arguments onto the call stack; a fold does not.
  const [yearMin, yearMax] = useMemo(
    () =>
      projects.reduce<[number, number]>(
        ([lo, hi], p) => [Math.min(lo, p.year), Math.max(hi, p.year)],
        [Number.POSITIVE_INFINITY, Number.NEGATIVE_INFINITY]
      ),
    [projects]
  );

  // Null until the data arrives, so the slider lands on the newest year of whatever loaded.
  const [chosenYear, setChosenYear] = useState<number | null>(null);
  const year = chosenYear ?? yearMax;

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
            setChosenYear(Number(event.target.value));
          }}
        />
      </label>
      <span className="project-count">{visible.length} proyectos</span>
      {dataset && (
        <span
          className={dataset.origin === "simulated" ? "data-source is-simulated" : "data-source"}
          data-testid="data-source"
        >
          {dataset.attribution}
        </span>
      )}
      <span className="hint">Haz clic en un punto o hexágono</span>
    </div>
  );
}
