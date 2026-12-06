import { useState } from "react";

import type { Map as MaplibreMap } from "maplibre-gl";

import { ChileMap } from "@/components/ChileMap";
import { ProjectCard } from "@/components/ProjectCard";
import { ProjectOverlay, type ProjectsState } from "@/components/ProjectOverlay";
import { SimilaresConsulta } from "@/components/SimilaresConsulta";
import type { ProjectSelection } from "@/map/projectLayers";

import { loadSimilares, useMapProjects } from "./data";
import { ProjectFicha } from "./ProjectFicha";
import { type OpenProject, ProjectPanel } from "./ProjectPanel";

import "@/map/projects.css";
import "./similares-consulta.css";

// The 3D Chile map (HIF-8/HIF-54), with the deck.gl project layer attached through ChileMap's
// onMapReady and fed from the projects API (HIF-131). The same map is the similares consulta's
// input (HIF-46): a double-click on any point fires the report, which renders beside the point
// over this map. Its parts still live in components/ and map/ until HIF-78 moves them here.
// Picking a project opens its ficha (HIF-51); picking a hexagon bin shows its outcome breakdown.
interface Props {
  onOpenProject?: OpenProject;
  /** Whether someone is signed in: only then may a failed e-SEIA fetch be retried (app/ knows). */
  signedIn?: boolean;
}

export function MapScreen({ onOpenProject, signedIn = false }: Props = {}) {
  // "Ver el proyecto" on the panel and the ficha, when app/ supplies where to open it.
  const open = onOpenProject === undefined ? {} : { onOpenProject };
  const [map, setMap] = useState<MaplibreMap | null>(null);
  const [selection, setSelection] = useState<ProjectSelection>({ kind: "none" });
  // The ficha opened from a similar's "Ver ficha"; a map pick replaces it.
  const [similarFicha, setSimilarFicha] = useState<number | null>(null);
  const [reportOpen, setReportOpen] = useState(false);
  const query = useMapProjects();
  const projects: ProjectsState =
    query.status === "pending"
      ? { kind: "loading" }
      : query.status === "error"
        ? { kind: "error", message: query.error.message }
        : { kind: "loaded", ...query.data };
  const close = () => {
    setSimilarFicha(null);
    setSelection({ kind: "none" });
  };

  return (
    // display: contents keeps the children laid out against the map's own container.
    <div className={reportOpen ? "map-screen map-screen--report-open" : "map-screen"}>
      <ChileMap onMapReady={setMap} />
      {map !== null ? (
        <ProjectOverlay
          map={map}
          projects={projects}
          onSelect={(next) => {
            setSimilarFicha(null);
            setSelection(next);
          }}
        />
      ) : null}
      {map !== null ? (
        <SimilaresConsulta
          map={map}
          load={loadSimilares}
          onConsulta={close}
          onOpenFicha={(seiaId) => {
            setSelection({ kind: "none" });
            setSimilarFicha(seiaId);
          }}
          onReportOpenChange={setReportOpen}
        />
      ) : null}
      {/* One project opens its e-SEIA ficha; a project from another origin has none and opens its
          detail; a hexagon of many keeps the card. */}
      <MapDetail
        selection={selection}
        similarFicha={similarFicha}
        onClose={close}
        open={open}
        canRetryFetch={signedIn}
      />
    </div>
  );
}

interface DetailProps {
  selection: ProjectSelection;
  similarFicha: number | null;
  onClose: () => void;
  open: { onOpenProject?: OpenProject };
  canRetryFetch: boolean;
}

function MapDetail({ selection, similarFicha, onClose, open, canRetryFetch }: DetailProps) {
  if (similarFicha !== null)
    return (
      <ProjectFicha
        seiaId={similarFicha}
        onClose={onClose}
        canRetryFetch={canRetryFetch}
        {...open}
      />
    );
  if (selection.kind !== "project") return <ProjectCard selection={selection} onClose={onClose} />;
  if (selection.project.seiaId !== null) {
    return (
      <ProjectFicha
        seiaId={selection.project.seiaId}
        onClose={onClose}
        canRetryFetch={canRetryFetch}
        {...open}
      />
    );
  }
  return (
    <div className="project-card">
      <ProjectPanel id={selection.project.id} onClose={onClose} {...open} />
    </div>
  );
}
