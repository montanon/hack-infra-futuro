import { useState } from "react";

import type { Map as MaplibreMap } from "maplibre-gl";

import { ChileMap } from "@/components/ChileMap";
import { ProjectCard } from "@/components/ProjectCard";
import { ProjectOverlay, type ProjectsState } from "@/components/ProjectOverlay";
import type { ProjectSelection } from "@/map/projectLayers";

import { useMapProjects } from "./data";
import { ProjectPanel } from "./ProjectPanel";

import "@/map/projects.css";

// The 3D Chile map (HIF-8/HIF-54), with the deck.gl project layer attached through ChileMap's
// onMapReady and fed from the projects API (HIF-131). Its parts still live in components/ and
// map/ until HIF-78 moves them here.
export function MapScreen() {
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
      {/* One project opens its detail from the API; a hexagon of many keeps the card. */}
      {selection.kind === "project" ? (
        <div className="project-card">
          <ProjectPanel id={selection.project.id} onClose={close} />
        </div>
      ) : (
        <ProjectCard selection={selection} onClose={close} />
      )}
    </>
  );
}
