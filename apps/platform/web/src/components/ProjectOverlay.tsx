import { useCallback, useEffect, useMemo, useRef, useState } from "react";

import { MapLibreOverlay } from "@deck.gl/maplibre";
import type { Map as MaplibreMap } from "maplibre-gl";

import { ProjectFilters } from "@/components/ProjectFilters";
import { yearRange } from "@/map/project";
import type { Project } from "@/map/project";
import { PICKING_RADIUS_PIXELS, createProjectLayers, hoverKeyOf } from "@/map/projectLayers";
import type { LayerMode, ProjectSelection } from "@/map/projectLayers";
import { zoomBand } from "@/map/zoomBands";
import { ALL_OUTCOMES_FILTER, filterProjects, sectorsByFrequency } from "@/map/projectFilters";
import type { Outcome } from "@/map/outcomes";

const EMPTY_PROJECTS: Project[] = [];

// Loading, loaded, and failed-to-load are three distinct states (frontend rule 2): a failed
// fetch must never render as an empty map, and a loading map must not look identical to one
// that is simply filtered down to nothing. The map screen reads the projects API (HIF-131).
export type ProjectsState =
  | { kind: "loading" }
  | { kind: "error"; message: string }
  | { kind: "loaded"; projects: Project[]; truncated: boolean; offshore: number };

interface Props {
  map: MaplibreMap;
  projects: ProjectsState;
  onSelect: (selection: ProjectSelection) => void;
}

/** Loading, failed, or loaded with nothing to draw: each says so, never a blank map. */
function ProjectsStatus({ state }: { state: ProjectsState }) {
  switch (state.kind) {
    case "loading":
      return (
        <p className="project-overlay-status" role="status">
          Cargando proyectos…
        </p>
      );
    case "error":
      return (
        <div className="project-overlay-status project-overlay-status--error" role="alert">
          <p>No se pudieron cargar los proyectos: {state.message}</p>
        </div>
      );
    case "loaded":
      return state.projects.length === 0 ? (
        <p className="project-overlay-status" role="status">
          Aún no hay proyectos con ubicación en la base de datos.
        </p>
      ) : null;
  }
}

const NO_NOTES = { truncated: false, offshore: 0 };

/** What the drawn set leaves out, said rather than hidden. */
function DataNotes({ truncated, offshore }: { truncated: boolean; offshore: number }) {
  return (
    <>
      {truncated && (
        <span className="data-scope" role="status">
          Se muestra solo una parte de los proyectos: hay más de los que el mapa carga a la vez.
        </span>
      )}
      {/* The SEA's export puts some points far out at sea (HIF-70): left off, never silently. */}
      {offshore > 0 && (
        <span className="data-scope">
          {`${String(offshore)} ${
            offshore === 1 ? "proyecto" : "proyectos"
          } con ubicación por verificar no se muestran.`}
        </span>
      )}
    </>
  );
}

/**
 * Attaches a deck.gl overlay (overlaid mode — the deck canvas sits on top of the map) to a
 * maplibre map and owns the layer-mode toggle, the filters and the zoom the layers are built
 * for. Emits picks upward; it does not render project details itself.
 */
export function ProjectOverlay({ map, projects: state, onSelect }: Props) {
  const overlayRef = useRef<MapLibreOverlay | null>(null);
  const [mode, setMode] = useState<LayerMode>("points");

  const projects = state.kind === "loaded" ? state.projects : EMPTY_PROJECTS;
  const { truncated, offshore } = state.kind === "loaded" ? state : NO_NOTES;

  // What a symbol stands for depends on how far out the camera is, but only per zoom band
  // (HIF-237): the state holds the band, so React re-renders when the camera crosses a band
  // edge and not on the frames in between.
  const [zoom, setZoom] = useState(() => zoomBand(map.getZoom()));
  useEffect(() => {
    const readZoom = () => {
      setZoom(zoomBand(map.getZoom()));
    };
    readZoom();
    map.on("zoom", readZoom);
    return () => {
      map.off("zoom", readZoom);
    };
  }, [map]);

  // `Math.min(...projects)` would spread tens of thousands of arguments onto the call stack; a fold does not.
  // The empty case has to be named: folding nothing leaves ±Infinity, which renders sliders
  // with nonsense bounds for however long the fetch takes.
  const bounds = useMemo(() => yearRange(projects), [projects]);
  // Null until the data arrives, so the range lands on the span of whatever loaded.
  const [chosenYears, setChosenYears] = useState<[number, number] | null>(null);
  const years = chosenYears ?? bounds;
  const [outcomes, setOutcomes] = useState<ReadonlySet<Outcome>>(ALL_OUTCOMES_FILTER);
  const [sector, setSector] = useState<string | null>(null);
  // A large share of the projects carry no filing year (SNIFA has no matching row): included
  // by default, so narrowing the year range narrows what has a year rather than also hiding
  // everything that does not. The exact count shown in the UI is computed from the data.
  const [includeUnknownYear, setIncludeUnknownYear] = useState(true);

  const sectors = useMemo(() => sectorsByFrequency(projects), [projects]);
  const unknownYearCount = useMemo(
    () => projects.filter((p) => p.year === null).length,
    [projects]
  );
  const visible = useMemo(
    () => filterProjects(projects, { outcomes, sector, years, includeUnknownYear }),
    [projects, outcomes, sector, years, includeUnknownYear]
  );

  const toggleOutcome = (outcome: Outcome) => {
    setOutcomes((current) => {
      const next = new Set(current);
      if (!next.delete(outcome)) next.add(outcome);
      return next;
    });
  };

  // The symbol under the cursor, drawn a little bigger (HIF-183).
  const [hovered, setHovered] = useState<string | null>(null);

  useEffect(() => {
    const canvas = map.getCanvas();
    const control = new MapLibreOverlay({
      layers: [],
      // A near miss still lands: picks reach past the edge of the drawn dot (HIF-183).
      pickingRadius: PICKING_RADIUS_PIXELS,
      onHover: (info) => {
        setHovered(hoverKeyOf(info.object));
        // In overlaid mode deck.gl's canvas ignores the pointer, so its own getCursor never
        // shows; the cursor goes on the map's canvas, and "" hands it back to MapLibre.
        canvas.style.cursor = info.picked && info.object !== undefined ? "pointer" : "";
      },
    });
    map.addControl(control);
    overlayRef.current = control;
    return () => {
      overlayRef.current = null;
      canvas.style.cursor = "";
      map.removeControl(control);
    };
  }, [map]);

  // The parent may pass a fresh callback every render; the layers must not rebuild for it.
  const onSelectRef = useRef(onSelect);
  useEffect(() => {
    onSelectRef.current = onSelect;
  }, [onSelect]);
  const select = useCallback((selection: ProjectSelection) => {
    onSelectRef.current(selection);
  }, []);

  // Declared after the attach effect so `overlayRef` is always current: on mount and on
  // a `map` change the control exists by the time this runs.
  useEffect(() => {
    overlayRef.current?.setProps({
      layers: createProjectLayers(visible, mode, zoom, { onSelect: select, hovered }),
    });
  }, [map, visible, mode, zoom, select, hovered]);

  return (
    <div className="project-overlay-controls">
      <ProjectsStatus state={state} />
      {projects.length > 0 && (
        <>
          <ProjectFilters
            outcomes={outcomes}
            onToggleOutcome={toggleOutcome}
            sector={sector}
            sectors={sectors}
            onSector={setSector}
            years={years}
            bounds={bounds}
            onYears={setChosenYears}
            includeUnknownYear={includeUnknownYear}
            onIncludeUnknownYear={setIncludeUnknownYear}
            unknownYearCount={unknownYearCount}
            header={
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
            }
          >
            <span className="project-count">
              {`${String(visible.length)} ${visible.length === 1 ? "proyecto" : "proyectos"}`}
            </span>
            {/* An empty map with no explanation looks like a broken map (frontend rule 2). */}
            {visible.length === 0 && (
              <p className="project-empty" role="status">
                Ningún proyecto cumple estos filtros.
              </p>
            )}
            <DataNotes truncated={truncated} offshore={offshore} />
            {/* Provenance stays one disclosure away: the scope is a long export paragraph, and
              reading it raw made the panel a wall of text. Collapsed it stays honest and out
              of the demo's way. */}
            <details className="data-provenance">
              <summary>Fuente y alcance de los datos</summary>
              {/* Placeholder and missing locations never reach the map (docs/data/seia-seed.md). */}
              <span>Proyectos del SEIA con ubicación levantada</span>
              <span className="data-source" data-testid="data-source">
                Servicio de Evaluación Ambiental (SEA), e-SEIA
              </span>
            </details>
          </ProjectFilters>
        </>
      )}
    </div>
  );
}
