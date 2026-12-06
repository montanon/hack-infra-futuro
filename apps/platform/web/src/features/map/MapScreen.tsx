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
export function MapScreen({ onOpenProject }: { onOpenProject?: OpenProject } = {}) {
  // "Ver el proyecto" on the panel and the ficha, when app/ supplies where to open it.
  const open = onOpenProject === undefined ? {} : { onOpenProject };
  const [map, setMap] = useState<MaplibreMap | null>(null);
  const [selection, setSelection] = useState<ProjectSelection>({ kind: "none" });
  const query = useMapProjects();
  const projects: ProjectsState =
    query.status === "pending"
      ? { kind: "loading" }
      : query.status === "error"
        ? { kind: "error", message: query.error.message }
        : { kind: "loaded", ...query.data };
  const close = () => {
    setSelection({ kind: "none" });
  };

  return (
    <>
      <ChileMap onMapReady={setMap} />
      {map !== null ? (
        <ProjectOverlay map={map} projects={projects} onSelect={setSelection} />
      ) : null}
      {map !== null ? (
        <SimilaresConsulta map={map} load={loadSimilares} onConsulta={close} />
      ) : null}
      {/* One project opens its e-SEIA ficha; a project from another origin has none and opens its
          detail; a hexagon of many keeps the card. */}
      {selection.kind === "project" && selection.project.seiaId !== null ? (
        <ProjectFicha seiaId={selection.project.seiaId} onClose={close} {...open} />
      ) : selection.kind === "project" ? (
        <div className="project-card">
          <ProjectPanel id={selection.project.id} onClose={close} {...open} />
        </div>
      ) : (
        <ProjectCard selection={selection} onClose={close} />
      )}
    </>
  );
}
