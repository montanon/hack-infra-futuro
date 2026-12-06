import { useEffect, useMemo, useRef, useState } from "react";

import { MapLibreOverlay } from "@deck.gl/maplibre";
import type { Map as MaplibreMap } from "maplibre-gl";

import { ProjectFilters } from "@/components/ProjectFilters";
import { quantiseZoom } from "@/map/clusters";
import { loadProjectDataset, yearRange } from "@/map/dataset";
import type { Project, ProjectDataset } from "@/map/dataset";
import { PICKING_RADIUS_PIXELS, createProjectLayers, hoverKeyOf } from "@/map/projectLayers";
import type { LayerMode, ProjectSelection } from "@/map/projectLayers";
import { ALL_OUTCOMES_FILTER, filterProjects, sectorsByFrequency } from "@/map/projectFilters";
import type { Outcome } from "@/map/outcomes";

const EMPTY_PROJECTS: Project[] = [];

interface Props {
  map: MaplibreMap;
  onSelect: (selection: ProjectSelection) => void;
}

// Loading, loaded, and failed-to-load are three distinct states (frontend rule 2): a failed
// fetch must never render as an empty map, and a loading map must not look identical to one
// that is simply filtered down to nothing.
type DatasetState =
  | { kind: "loading" }
  | { kind: "error"; message: string }
  | { kind: "loaded"; dataset: ProjectDataset };

function describeError(err: unknown): string {
  if (err instanceof Error) return err.message;
  return String(err);
}

/** What the dataset hides or only half-trusts, disclosed plainly — never silently. */
function DataDisclosure({ dataset }: { dataset: ProjectDataset }) {
  return (
    <>
      {/* The export claims validated locations; the pipeline re-checks them and the rows
          that fail stay out of the map. Hiding them silently would misstate the data. */}
      {dataset.locationSuspectCount > 0 && (
        <span className="data-scope">
          {`${String(dataset.locationSuspectCount)} ${
            dataset.locationSuspectCount === 1 ? "proyecto" : "proyectos"
          } con ubicación por verificar no se muestran.`}
        </span>
      )}
      {/* Kernel-only projects are real but the SEA never validated their declared
          coordinates (HIF-167): drawn muted, and said so plainly. */}
      {dataset.locationUnvalidatedCount > 0 && (
        <span className="data-scope">
          {`${String(dataset.locationUnvalidatedCount)} ${
            dataset.locationUnvalidatedCount === 1 ? "proyecto" : "proyectos"
          } con ubicación declarada no validada por el SEA se muestran atenuados.`}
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
export function ProjectOverlay({ map, onSelect }: Props) {
  const overlayRef = useRef<MapLibreOverlay | null>(null);
  const [mode, setMode] = useState<LayerMode>("points");

  const [state, setState] = useState<DatasetState>({ kind: "loading" });
  useEffect(() => {
    let alive = true;
    loadProjectDataset()
      .then((dataset) => {
        if (alive) setState({ kind: "loaded", dataset });
      })
      .catch((err: unknown) => {
        if (alive) setState({ kind: "error", message: describeError(err) });
      });
    return () => {
      alive = false;
    };
  }, []);

  const projects = state.kind === "loaded" ? state.dataset.projects : EMPTY_PROJECTS;

  // What a symbol stands for depends on how far out the camera is, so the layers are rebuilt
  // when the zoom changes — snapped to a step, so a drag does not regrid on every frame.
  const [zoom, setZoom] = useState(() => quantiseZoom(map.getZoom()));
  useEffect(() => {
    const readZoom = () => {
      setZoom(quantiseZoom(map.getZoom()));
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

  // Declared after the attach effect so `overlayRef` is always current: on mount and on
  // a `map` change the control exists by the time this runs.
  useEffect(() => {
    overlayRef.current?.setProps({
      layers: createProjectLayers(visible, mode, zoom, { onSelect, hovered }),
    });
  }, [map, visible, mode, zoom, onSelect, hovered]);

  return (
    <div className="project-overlay-controls">
      {state.kind === "loading" && (
        <p className="project-overlay-status" role="status">
          Cargando proyectos…
        </p>
      )}
      {state.kind === "error" && (
        <div className="project-overlay-status project-overlay-status--error" role="alert">
          <p>No se pudo cargar el conjunto de proyectos: {state.message}</p>
        </div>
      )}
      {state.kind === "loaded" && (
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
            <DataDisclosure dataset={state.dataset} />
            {/* Provenance stays one disclosure away: the scope is a long export paragraph, and
              reading it raw made the panel a wall of text. Collapsed it stays honest and out
              of the demo's way. */}
            <details className="data-provenance">
              <summary>Fuente y alcance de los datos</summary>
              <span>{state.dataset.scope}</span>
              <span className="data-source" data-testid="data-source">
                {`${state.dataset.attribution} · capturado ${state.dataset.captured}`}
              </span>
            </details>
          </ProjectFilters>
        </>
      )}
    </div>
  );
}
