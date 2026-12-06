import { useState } from "react";

import type { Map as MaplibreMap } from "maplibre-gl";

import { ChileMap } from "@/components/ChileMap";
import { ProjectCard } from "@/components/ProjectCard";
import { ProjectOverlay } from "@/components/ProjectOverlay";
import { SimilaresConsulta } from "@/components/SimilaresConsulta";
import type { ProjectSelection } from "@/map/projectLayers";

import "@/map/projects.css";
import "./similares-consulta.css";

import { loadSimilares } from "./data";
import { ProjectFicha } from "./ProjectFicha";

// The 3D Chile map (HIF-8/HIF-54) with the deck.gl project layer attached through ChileMap's
// onMapReady. The same map is the similares consulta's input (HIF-46): a double-click on any
// point fires the report, which renders beside the point over this map. Its parts still live
// in components/ and map/ until HIF-78 moves them here. Picking a project opens its ficha
// (HIF-51); picking a hexagon bin shows its outcome breakdown.
export function MapScreen() {
  const [map, setMap] = useState<MaplibreMap | null>(null);
  const [selection, setSelection] = useState<ProjectSelection>({ kind: "none" });

  const close = () => {
    setSelection({ kind: "none" });
  };

  return (
    <>
      <ChileMap onMapReady={setMap} />
      {map !== null ? <ProjectOverlay map={map} onSelect={setSelection} /> : null}
      {map !== null ? <SimilaresConsulta map={map} load={loadSimilares} /> : null}
      {selection.kind === "project" ? (
        <ProjectFicha seiaId={selection.project.id} onClose={close} />
      ) : (
        <ProjectCard selection={selection} onClose={close} />
      )}
    </>
  );
}
